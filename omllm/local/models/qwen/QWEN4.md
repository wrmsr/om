# Qwen4 (Qwen4-35B-A3B)

Running `Qwen4-35B-A3B` (HF `model_type: qwen4_moe` / `qwen4_moe_text`) on `omllm/local`: what differs from
Qwen3.8-Flash-Next (`qwen4_exp`, see `FLASHNEXT.md`), the tokenizer and anti-injection chat protocol, the
native FP8 / grouped-MM / PLE / commit optimizations, measured quality and throughput on RTX 5090 + RTX 5080,
and ready-to-run commands.


## 1. Architecture vs Flash-Next

Qwen4-35B-A3B shares the `Qwen4ExpArchitecture` block stack with Flash-Next (3:1 Gated DeltaNet to Qwen Sparse
Attention, 4-branch Gated Residual, routed + shared MoE after every mixer, host-resident n-gram PLE, and a
single-layer hybrid QSA+MoE MTP draft head), with a smaller active footprint and a 1M native context window:

| | Qwen3.8-Flash-Next (`qwen4_exp`) | Qwen4-35B-A3B (`qwen4_moe`) |
| --- | --- | --- |
| Backbone / active params | 125B / ~6B active | 35B / ~3.1B active |
| Layers | 48 (36 GDN + 12 QSA, 3:1) | 40 (30 GDN + 10 QSA, 3:1) |
| Hidden size & branches | 2560 x 4 (`hc_lowrank=320`) | 2048 x 4 (`hc_lowrank=256`) |
| GDN geometry & gate | 16k / 48v x 128, conv 4, `silu` gate | 16k / 32v x 128, conv 4, `sigmoid` gate |
| QSA attention | 24q / 2kv x 256, RoPE 64, budget 2048 (blocks of 4) | 16q / 2kv x 256, RoPE 64, budget 2048 (blocks of 4) |
| MoE FFN | 512 experts, top 10 x 640 + shared 640 | 256 experts, top 8 x 512 + shared 512 |
| Host PLE table | layer 1, 320M x 160 (~48 GiB FP8) | layer 1, 160M x 128 (19.07 GiB FP8, 128 shards) |
| MTP draft head | 1 layer (QSA + MoE) | 1 layer (QSA + MoE), untied `lm_head` |
| Native context | 262,144 (1M with YaRN) | 1,048,576 (`rope_theta=10_000_000`) |
| KV per token (FP8 / BF16) | 12 KB / 24 KB | 10 KB / 20 KB (1.28 GiB FP8 at 128K) |
| Tokenizer | HF `tokenizer.json` | Native `tiktoken.model` (+ `tokenizer-compat/` fallback) |
| Chat protocol | ChatML (`chatml.py`) | Qwen4 anti-injection ChatML (`qwen4.py`) |

Key architectural and checkpoint-format additions over `qwen4_exp`:

- **Nested config & GDN output gate**: `Qwen4ExpConfig.from_hf` recognizes `qwen4_moe` / `qwen4_moe_text`,
  unwraps `text_config` and nested `mtp` blocks, and carries `output_gate` (`'sigmoid'` for Qwen4 vs `'silu'`
  for Qwen3.5 / Flash-Next) through `GatedDeltaNet`.
- **Checkpoint formats**:
  - `Qwen/Qwen4-35B-A3B-FP8`: per-expert 2-D block-scaled FP8 (`[128, 128]`), 128-shard FP8 PLE table
    (`ShardedFp8Table`), and BF16 non-expert dense weights.
  - Official BF16 / NVFP4 MTP checkpoints: fused 3-D expert tensors (`mlp.experts.gate_up_proj` `[E, 2I, H]` and
    `down_proj` `[E, H, I]`) loaded natively as dense 3-D weights or quantized into cached `QExperts`, plus
    `ShardedDenseTable` for sharded BF16/F16/F32 host PLE tables.
- **Native `tiktoken.model` tokenizer**: `Tokenizer.from_tiktoken` (`tokenizer.py`) parses Qwen4's base64
  rank table directly with zero external tokenizer dependencies (leftmost-minimum-rank BPE with an `O(N log N)`
  heap path for pieces > 64 bytes), honoring `pretokenize_regex` and `added_tokens_decoder` from
  `tokenizer_config.json`, with automatic fallback to `tokenizer-compat/tokenizer.json` if present.
- **Qwen4 chat protocol & anti-injection (`models/qwen/serve/qwen4.py`)**: `Qwen4ChatProtocol` (registered in
  `QWEN4_CHAT_FAMILY` at priority 5, above generic ChatML) implements `qwen4_escape` / `qwen4_unescape` so
  user/tool payloads containing `<|im_start|>`, `<|im_end|>`, `<think>`, `</think>`, `<tool_call>`, etc. are
  tokenized as plain text rather than control tokens. Verified char-for-char across all 72 combinations of the
  black-box Jinja oracle (`models/qwen/serve/tests/oracle.py`) and exact token-ID parity on the official
  tokenizer test vectors.


## 2. Engine and Kernel Optimizations

Every fast path sits behind `Ops` / `StateLayout` / `LayerEmbedding` with a composed reference fallback and
parity tests:

- **Native Block-FP8 Experts (`TorchBlockFp8Experts`)**:
  - On `bits=None` and `bits >= 8`, 2-D block-scaled FP8 expert stacks are adopted directly as `float8_e4m3fn`
    with their original `scale_inv` (no dequantization or second rounding).
  - Decode / verify runs `_fp8_block_gemv_experts_kernel` (`backends/torch_triton.py`), folding the scalar block
    scale into the 1-D input tile before hardware FP8 conversion and saturating ~1.8 TB/s on RTX 5090.
  - Prefill runs batch 3-D `_fp8_block_dequant_kernel` (and 3-D `dequantize` for `TorchQExperts`) followed by
    `torch._grouped_mm` inside `TorchOps.expert_linear_grouped`, keeping warm prefill flat at ~4,500 tok/s
    across 4K to 32K tokens.
  - `_qgemv_experts_kernel` defers the K-axis `tl.sum` until after the K loop (1.10 - 1.22x faster int4/int8
    expert GEMV).
- **PLE Host-Table Path (`ops/hosttable.py`, `models/qwen/core/ple.py`, `decode/decoder.py`)**:
  - `ShardedFp8Table` and `ShardedDenseTable` use a `memoryview` + `bytearray` gather with a single vectorized
    LUT/BF16 decode up to 256 rows (`T=1..16`, 3 - 9x faster than per-row indexing / argsort) and hint
    `MADV_RANDOM` on memmapped shards to prevent sequential readahead amplification.
  - `NGramLayerEmbedding._ids_fast_1d` hashes `B=1, T<=16` steps in pure Python integers (~3 us at `T=1`,
    ~12 us at `T=5`, 5 - 23x faster than `NumpyOps` dispatch).
  - `Decoder` mirrors host-side `LayerEmbedding` state across `step`, `verify`, `commit`, `snapshot`/`restore`,
    and external `flat` updates: steady-state plain decode, static prefill, and lookup drafts perform zero
    device->host readbacks before launching the captured step, and speculative rounds overlap GPU `_settle`
    with the CPU PLE table gather.
- **Fused `select_at_into` (`backends/torch_fused.py`, `core/mixing.py`, `decode/decoder.py`)**:
  - `TorchOps.select_at` and `select_at_into` replace PyTorch's `index_elementwise_kernel` + copy chain in
    `Decoder._settle_fn` via `StateLayout.commit_into`, writing selected recurrent states directly into the
    carried static buffers (2.89x faster GPU settle across 60 GDN states: 416.6 us -> 144.1 us).
- **Zero Graph Breaks under `torch.compile`**:
  - Verified under `torch._dynamo.error_on_graph_break(True)` with `recomp=0` on both 1-GPU `int4/km` and
    2-GPU Native Block-FP8 (both BF16 dense and `int8` dense) across plain decode, MTP speculative decode, and
    adaptive speculation.


## 3. Quality and Benchmarks (RTX 5090 32 GiB + RTX 5080 16 GiB)

All numbers below were measured on `Qwen/Qwen4-35B-A3B-FP8` with `--kv-dtype fp8`, `--compile`, and tuned
Triton GEMV configs (`entrypoints/tune`).

### Quantization Quality (2,048 tokens of `omllm/local/backends/torch.py`)

| Configuration | GPUs | Resident VRAM (with MTP) | Load time | Mean KL (nats) | Median KL | Top-1 agree | PPL (ref 2.865) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Native Block-FP8 experts + BF16 dense (`--quant none`) | 2 (5090+5080) | 36.12 GiB | 14.8 s | 0 (ref) | 0 | 100.0% | 2.865 |
| Native Block-FP8 experts + `int8` dense (`--quant int8`) | 2 (5090+5080) | 33.46 GiB | 18.3 s | 0.0119 | 0.0013 | 96.3% | 2.842 |
| `int4/km` (`--quant int4 --policy km`, warm `ParamCache`) | 1 (5090) | 19.66 GiB | 9.7 s | 0.0567 | 0.0065 | 93.2% | 2.923* |

\* Measured against a 2-GPU FP8 ref run with `ppl = 2.836` on the same slice.

### Compiled Decode Throughput (200-token coding prompt, `--draft-vocab 65536`, `recomp=0`)

| Configuration | Plain (`spec=0`) | `--spec 3` | `--spec 4` | `--spec 3,6,11` |
| --- | --- | --- | --- | --- |
| 1-GPU RTX 5090 `int4/km` + tuned | **205.9 tok/s** | **346.9 tok/s** (2.50 tok/rnd) | **345.0 tok/s** (2.74 tok/rnd) | 314.3 tok/s |
| 2-GPU 5090+5080 FP8 experts + `int8` dense + tuned | **164.8 tok/s** | 243.1 tok/s (2.22 tok/rnd) | **254.2 tok/s** (2.56 tok/rnd) | -- |
| 2-GPU 5090+5080 FP8 experts + BF16 dense | 134.5 tok/s | 226.3 tok/s (2.47 tok/rnd) | 218.9 tok/s (2.63 tok/rnd) | -- |

### Long-Context Prefill, Decode, and Retrieval (1-GPU RTX 5090 `int4/km`, `--kv-dtype fp8`)

| Context length | Warm prefill | Warm plain decode | Peak VRAM | Needle-in-a-Haystack |
| --- | --- | --- | --- | --- |
| 4,096 | 4,501 tok/s (0.91 s) | 205.9 tok/s (4.86 ms/tok) | ~20.1 GiB | -- |
| 32,768 | 4,547 tok/s (7.21 s) | -- | ~21.0 GiB | -- |
| 65,536 | 3,044 tok/s (21.53 s) | -- | 22.46 GiB | PASS (depth 35%) |
| 131,072 | 3,411 - 3,798 tok/s (34.5 - 38.4 s) | **185.6 tok/s** (5.39 ms/tok) | 22.81 - 24.41 GiB | PASS (depth 60%) |


## 4. Recommended Commands

### Single RTX 5090 (32 GiB): `int4/km` (~19.7 GiB resident, 12.3 GiB free for 128K - 256K+ context)

```bash
# 1. One-time GEMV launch tuning (~2.5 min):
./python -m omllm.local.entrypoints.tune \
  --model /ocache/models/Qwen4-35B-A3B-FP8 \
  --quant int4 --policy km --draft-vocab 65536 -m 5 \
  --out /ocache/qwen4-int4-km/gemv-int4.json

# 2. Interactive / CLI generation (first run populates ParamCache + compile cache):
./python -m omllm.local.entrypoints.generate \
  --model /ocache/models/Qwen4-35B-A3B-FP8 \
  --device cuda:0 --quant int4 --policy km --quant-native \
  --cache-dir /ocache/qwen4-int4-km \
  --triton-tuned /ocache/qwen4-int4-km/gemv-int4.json \
  --compile --compile-cache /ocache/qwen4-int4-km/compile-cache \
  --kv-dtype fp8 --spec 3 --draft-vocab 65536 \
  --think --reasoning-effort low --prefix-cache \
  "Explain lock-free ring buffers."

# 3. OpenAI-compatible HTTP server:
./python -m omllm.local.entrypoints.serve \
  --model /ocache/models/Qwen4-35B-A3B-FP8 \
  --device cuda:0 --quant int4 --policy km --quant-native \
  --cache-dir /ocache/qwen4-int4-km \
  --triton-tuned /ocache/qwen4-int4-km/gemv-int4.json \
  --compile --compile-cache /ocache/qwen4-int4-km/compile-cache \
  --kv-dtype fp8 --spec 3 --draft-vocab 65536 \
  --capacity 65536 --port 8000
```

### Dual GPU (RTX 5090 + RTX 5080, 48 GiB): Native FP8 Experts + `int8` Dense (~33.5 GiB resident, KL 0.012 nats)

```bash
# 1. One-time int8 GEMV launch tuning (~15 s):
./python -m omllm.local.entrypoints.tune \
  --model /ocache/models/Qwen4-35B-A3B-FP8 \
  --quant int8 --draft-vocab 65536 -m 4 \
  --out /ocache/qwen4-fp8-2gpu/gemv-int8.json

# 2. Serve with native FP8 experts + int8 dense projections:
./python -m omllm.local.entrypoints.serve \
  --model /ocache/models/Qwen4-35B-A3B-FP8 \
  --device cuda:0,cuda:1 --quant int8 --quant-native \
  --triton-tuned /ocache/qwen4-fp8-2gpu/gemv-int8.json \
  --compile --compile-cache /ocache/qwen4-fp8-2gpu/compile-cache-int8 \
  --kv-dtype fp8 --spec 4 --draft-vocab 65536 \
  --capacity 65536 --port 8000
```

Omit `--quant int8` to keep the non-expert 2-D dense projections in BF16 (36.12 GiB resident, zero
quantization relative to the FP8 checkpoint).
