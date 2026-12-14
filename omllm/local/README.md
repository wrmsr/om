# qwen35-torch

A from-the-math implementation of the Qwen3.5 / 3.6 / 3.8 dense text models (HF `model_type: qwen3_5`, GGUF
arch `qwen35`), written once against a small backend seam (`Ops`) and run on torch, MLX core, tinygrad, or numpy, that
loads weights straight out of Ollama's blob store, plus a validation harness that uses `llama-server` as the oracle.

Three more architectures run on the same engine, each assembled from its own parts behind the same interfaces:
Qwen3.8-Flash-Next (`qwen4_exp`; models/qwen/FLASHNEXT.md), Qwen4-35B-A3B (`qwen4_moe`; models/qwen/QWEN4.md), and
Inkling 2 Mini (`inkling2_loop`; models/inkling/INKLING.md), which is not a Qwen
model at all -- its attention, residual stream, tokenizer pattern and chat protocol are its own, and it loads from its
lab's Hugging Face checkpoint, or a GGUF of it, with its experts in the packed float formats they are released in.

Dependencies: `numpy`, `regex`, and whichever backend you run on (`torch`, `mlx`, `tinygrad`). No `transformers`, no
mlx-lm / mlx.nn, no `safetensors` package (there is a 30-line reader in `load/weights.py`), no `gguf` package (the
relevant parts are vendored).

```
core/            a model, backend-free, as any architecture has it: the decoder (model.py) over layers that are a
                 mixer and a feed-forward with their connections to the residual stream (block.py, mixing.py's
                 interfaces) or a list of stateful sublayers (sublayers.py); what an attention layer's keys and
                 values are as decode state (kvstates.py) and what a layer sees and keeps of them (kvspans.py);
                 short convolutions over time as mixers (shortconv.py); the output head (heads.py), a static step's
                 position tables (positions.py), what a model hands a draft head of a position (readouts.py); the
                 base config, the functional cache, the decode slab
arch/            architectures: what blocks a checkpoint's layers are and how its parameters become them (base.py:
                 the interface; loading.py: `load_qwen35`, a model from a source whatever its architecture;
                 registry.py: which architecture, by the config's type)
ops/             the backend seam: `Ops` (abstract primitives + composed reference implementations of the
                 compound operations architectures share) and `OpsExtension`, a family's own operations
                 (base.py); `NumpyOps` the float64 golden (reference.py); weight-only int8/int4 affine quantization
                 (quant.py); microscaled float weights as checkpoints store them (microscaled.py: NVFP4, MXFP8)
backends/        torch (torch.py; the quantized and packed GEMVs, dequantizers and attention kernels in
                 torch_triton.py; kernels for small regular pieces any architecture may have in torch_fused.py),
                 MLX core (mlx.py; packed experts in mlx_microscaled.py), tinygrad (tinygrad.py), and backend
                 selection (backends.py). No backend names a model.
load/            the loader pipeline: what a source is, the safetensors reader, Ollama's store and how a model
                 named on a command line is found (weights.py); families.py: which source an HF directory, a GGUF
                 or an Ollama manifest gets; recipes and precision policies, the plan, materialization, the on-disk
                 parameter cache (paramcache.py); the vendored gguf reader (gguf/), an opened file of it
                 (gguffiles.py), its NVFP4 as ours (ggufmicroscaled.py)
decode/          the generation loop (loop.py) and its extension points: the one token source (tokens.py: verify
                 [pending, drafts] in one step), draft sources (drafts.py), logit processors (processors.py:
                 penalties), the sampler and rejection step (sampling.py), terminators, observers, state stores;
                 the static and functional decoders (decoder.py); GenerationRunner (runners.py)
spec/            draft sources that are no one model's: prompt lookup (lookup.py), test oracles (oracle.py), the
                 draws a head's source makes (draws.py); registry.py: which source a model's draft head takes
constrain/       tool-call / JSON-mode grammars -> per-step token masks (grammar.py: both call syntaxes), as a
                 logit processor; what the function syntax asks of a parameter's schema (schemas.py)
prefix/          prefix snapshots: exact-prefix reuse of decode state across requests, device + pinned-host tiers
                 (cache.py), as a state store (store.py)
serve/           chat protocols (protocols.py: how a checkpoint's conversations are written and read, and what a
                 parsed answer is), which one a tokenizer speaks and with what options (registry.py); the Engine
                 and the OpenAI chat-completions HTTP server (serving.py)
models/          what is one family's, laid out as the engine is (see "Model families" below):
  qwen/            the Qwen3.5 / 3.6 / 3.8 dense models, Qwen3.8-Flash-Next (FLASHNEXT.md) and Qwen4-35B-A3B
                   (QWEN4.md): arch/ (qwen35.py, qwen4exp.py), core/ (gated GQA attention with partial RoPE, Gated
                   DeltaNet, SwiGLU, the MTP draft head, the configs and parameter names; Flash-Next / Qwen4's
                   four-branch gated residual, mixture of experts, sparse attention and n-gram layer), load/
                   (layouts.py: which of their parameters stay float32, are never quantized, load fused; sources.py:
                   their GGUF, Ollama tensor-blob and Hugging Face sources), serve/ (chat.py: their ChatML formats,
                   the checkpoints' own and the legacy one, rendered and parsed; chatml.py: as a chat protocol;
                   qwen4.py: Qwen4's anti-injection ChatML protocol; templates.py: the reasoning-effort switch and the
                   plain rendering the command-line tools use), spec/ (mtp.py: the MTP head as a draft source), ops/
                   (the gated delta rule's operations; the fused step as a Triton kernel and as a Metal kernel)
  inkling/         Inkling 2 (INKLING.md): arch/ (inkling2.py, and dspark.py, its draft model's), core/ (its
                   residual stream of block sums, the loop, its attention and experts; dspark/, the block
                   drafter), load/ (checkpoints.py, ggufs.py, drafts.py: its checkpoint, its GGUFs, its draft
                   model's file), serve/ (protocols.py: its framed messages), constrain/ (framed.py: the grammar
                   controllers they need), spec/ (dspark.py: the drafter as a draft source), ops/ (its layers'
                   own operations and their Triton kernels)
inject/          assembly by omcore.inject: the composition root over each package's inject.py (role binders, one
                 config dataclass each); everything also assembles by hand
api.py           `generate` (the loop assembled by hand) and ManualGenerationRunner
tokenizer.py     byte-level BPE (the families' pre-tokenizer patterns by name) and native `tiktoken.model` rank
                 tables, special tokens, streaming decode; it carries the checkpoint's chat template and reads
                 nothing of it
entrypoints/     generate, serve, agent, tune (GEMV launch tables), kl (quality), validate (vs llama-server)
tests/           golden parity across backends, synthetic models, quantization, kernels, tracing, sampling,
                 prefix reuse, grammars, the chat formats, the server; and tools that need a real checkpoint:
                 bench.py (performance and transcripts), chat_oracle.py (our chat rendering against the
                 checkpoint's own template), agent_eval.py (file tasks through the agent loop). A family's tests
                 and tools are with it (models/*/*/tests/)
```

On the radar, not started: a `ggml` backend (ctypes to libggml; a lazy `Ops` whose calls emit graph nodes). It
fits the same seam.

## Run

```bash
pip install numpy regex torch               # and/or: pip install mlx
python -m pytest omllm/local/tests/test_parity.py    # no model needed; runs every backend that imports
python -m omllm.local.entrypoints.generate --model qwen3.5:0.8b -p "Why is the sky blue?"
python -m omllm.local.entrypoints.generate --model qwen3.5:0.8b --backend mlx --raw -p "The capital of France is"
python -m omllm.local.entrypoints.generate --model qwen3.5:0.8b --backend torch --device cuda --dtype bf16 -p "..."
```

`--model` accepts an Ollama name (`qwen3.5:0.8b`, `qwen3.8:27b`), a `.gguf` path, a blob path, or a Hugging Face
checkpoint directory (Inkling 2 is read from one, or from a GGUF: INKLING.md has the downloads). `--backend`
defaults to mlx on macOS when it is installed, torch otherwise; `numpy` is the (slow) reference.

## Quantizing it yourself

`--model` also takes a Hugging Face checkpoint directory (`HFSource`: config.json, tokenizer.json, the bf16
safetensors shards), so the original weights can be quantized here instead of requantizing Ollama's k-quants --
which our loader has to do, since it runs its own int4/int8 format: a Q4_K tensor dequantized and snapped to a
second 4-bit grid carries both roundings. Two knobs make the recipe ours:

- `quant.quantize(search=True)` (the default, `--no-quant-search` to disable): per group, try several shrunken
  ranges and refit scale and bias to the resulting codes by least squares, keep the least-error candidate -- what
  llama.cpp's k-quants do. ~13-15% less squared error than min/max at int4, same bytes, nothing at inference
  time. The numpy implementation is canonical on every backend: IEEE arithmetic and numpy's fixed-order
  reductions only, split across the machine's cores, so the same source quantizes to the same bytes on a CUDA
  box and on a Mac -- a parameter cache built on either is byte-identical (`python -m omllm.local.load.paramcache
  CACHE_DIR/<entry>` prints a checksum; `test_quant.py` checks torch- and MLX-built caches agree). About two
  minutes for the 27B on 16 cores. `TorchOps.quant_native = True` opts into an on-device version of the same
  search (a little faster, reductions in GPU order, so not byte-identical).
- `--policy km` (`model.POLICIES`): llama.cpp's Q4_K_M recipe with int8 where it uses Q6_K -- attention value
  projections, the down projections of the first and last eighth of the layers, the output head. A fused group
  whose parts would differ in width is loaded unfused. About +8% bytes on the 27B. `uniform` is the default.

The parameter cache keys on both (`...-int4-g64-km-s`), so recipes coexist. Which recipe is worth its bytes is
measured, not guessed, with `entrypoints/kl`: score a reference over real text once (bf16 on a 128 GB Mac is the
one to have; int8 of the 27B does not quite fit a 32 GB card next to its activations), then each candidate against
it -- mean KL of the next-token distributions, top-1 agreement, perplexities:

```bash
python -m omllm.local.entrypoints.kl --backend mlx --model qwen3.8:27b --text code.txt --save ref-bf16.npz
python -m omllm.local.entrypoints.kl --model qwen3.8:27b --quant int4 --text code.txt --ref ref-bf16.npz
python -m omllm.local.entrypoints.kl --model ~/hf/Qwen3.8-27B --quant int4 --policy km --text code.txt \
    --ref ref-bf16.npz
```

## The parameter cache

Loading a 27B from an Ollama GGUF costs about two minutes of gguf-py's numpy k-quant dequantization plus the
requantization, every launch. `--cache-dir DIR` (or `from_source(..., cache_dir=)`) keeps the finished
parameters under `DIR/<blob digest>-<quant>-g<group>/` as one memory-mapped `.npy` per array: f32 canonical
arrays for the dense tensors, packed `QWeight` codes + f32 scale/bias for the quantized ones (~18 GB for the
27B at int4). The first load fills it (quantizing on the device and exporting via `Ops.export_qweight`),
later loads hit and skip the GGUF entirely. The cache is backend-independent -- a cache built on torch loads
on MLX -- and per-entry, so a later `--spec` run just adds the draft head's tensors. Entries are written
atomically and a torn entry reads as a miss. Only worthwhile with `--quant` (an unquantized 27B would be 108 GB
of f32).

```bash
python -m omllm.local.entrypoints.generate --model qwen3.8:27b --quant int4 --cache-dir ./.cache/qwen ...
```

## Lazy imports

Every third-party import outside `tests/` -- numpy included -- is an `omcore.lang.proxy_import`, resolved on first
attribute access, so every module is importable with none of numpy / torch / mlx / tinygrad / triton installed,
and importing a backend module imports nothing but the package (`backends.available_backends` reports what is
installed with `lang.can_import`, without importing it). The consequences to keep in mind when editing: nothing
third-party may be evaluated at import time -- no module-level dtype tables (they are functions: `dtypes()`,
`_st_dtypes()`), no default argument values, no decorators (the Triton kernels are plain functions that
`torch_triton.ensure_kernels` jits into module globals -- `TorchOps` calls it when constructed with Triton on --
replacing the `triton` / `tl` proxies in the module globals with the real modules then, because Triton resolves
`tl` through the kernel's globals; and they must be plain module globals, not a factory's return value, or
torch.compile traces Triton's launcher as Python instead of lowering the launch as a user-defined kernel). Annotations
are fine: they are lazy on 3.15, which this package targets (no `from __future__ import annotations`). The vendored
`gguf/` package still imports numpy eagerly and is itself imported lazily, inside the functions that read a GGUF.

The tests keep to the same where it matters: Triton has no macOS build and CI's image has none, so the suite has to
pass without it. A test that runs a Triton kernel is decorated with `tests/tritonmodes.py`'s `triton_modes`, which
runs its body in a child process per Triton mode and skips it where torch or triton cannot be found; a test outside
that decorator must not call a kernel.

## Model families

What is one family's lives under `models/<family>/`, in subpackages named as the engine's are (`arch`, `core`,
`load`, `serve`, `constrain`, `spec`, `ops`), with its tests beside it and its document at its root. The engine is
everything else, and knows no family: it holds the interfaces (an `Architecture`, a `TensorSource`, a `ChatProtocol`,
a `DraftSource`, the layer and state-layout interfaces of core/mixing.py) and whatever more than one architecture can
use. The rule for where a thing goes is whether removing the family would remove it.

- **Dependencies point inward.** A family imports the engine; the engine never imports a family, except in the four
  tables whose whole job is to say which implementation a thing gets: arch/registry.py (by a config's type),
  load/families.py (by a checkpoint's `model_type`, a GGUF's architecture, an Ollama manifest), serve/registry.py (by
  what a tokenizer speaks), spec/registry.py (by a draft head's type). The entrypoints and the injector's composition
  root sit outside both and may name anything. One family never imports another. (A rule, not a check: see
  UNTANGLING.md 3.4.)
- **Kernels go with the family that needs them.** `Ops` holds what any model may use; an operation only one family's
  layers compute is that family's, as an `OpsExtension` (ops/base.py): a class of composed definitions over an
  `Ops` -- the reference, which every backend can run -- and, for a backend with a kernel, a subclass that overrides
  the operation. `Ops.extension` hands a layer the one for the backend it is run on (`inkling2_ops(ops).depth_mix(...)`,
  `qwen_ops(ops).gdn_step(...)`). The seam's rule is the same on both sides of the line: composed reference, optional
  override, a parity test. So Inkling 2's ten operations and their Triton kernels are in models/inkling/ops/, the
  gated delta rule with its Triton and Metal kernels in models/qwen/ops/, and backends/ keeps the kernels that serve
  any model: quantized and packed GEMVs, dequantizers, the attention kernels, short convolutions, windowed attention.
- **Adding a family** is a package under models/ and one line in each registry it has something for.

Still in the engine, and Qwen's: its tool-call syntaxes in the grammar (constrain/grammar.py: one acceptor holds
them with JSON, so taking them out is a refactor of the acceptor rather than a move), the `km` precision policy's
names (load/policies.py), and the engine's own tests, which use a small synthetic Qwen as their subject. Both
families' pre-tokenizer patterns are a table by name in tokenizer.py, as a checkpoint names them. A few
operations on the seam are used only by Qwen's layers today (`rope`, `sdpa_masked`, `head_rows`, the `sdpa_state`
forms) and stay there: they are attention and rotary operations any architecture may want, not that family's own.
The names `Qwen35` (the model class, any family's) and `load_qwen35` are the package's first model's.

## The Ops seam

`model.py` touches the world only through an `Ops` instance: plain array algebra (reshape, slicing, `+ * @`,
broadcasting) is done directly on backend arrays -- numpy, torch and MLX spell those the same -- and everything
else goes through `Ops` methods. `Ops` is an ABC with two tiers: abstract primitives every backend must supply
(`array`/`numpy`, `cast`, `exp`, `sum`, `concat`, `linear`, ...) and concrete, overridable model primitives
(`rms_norm`, `rope`, `sdpa`, `conv1d_causal`, `quantize`) whose default implementation is composed
from the primitives. (A family's own compound operations -- Qwen's gated delta rule, Inkling 2's stream reads -- are
extensions of the seam under the same two-tier rule: "Model families", above.) A new backend works as soon as the
abstract tier exists and gets faster as it overrides the second tier; `test_parity.py` checks every backend against the
numpy float64 golden at every tap.

Rules the shared code follows (and any new shared code must): no item assignment, no in-place ops, functional
state (`mixer(x, state) -> (y, state)`), explicit `ops.f32()` where accumulation must be f32, control flow on
shapes only. Those are exactly the constraints the captured decode step relies on (below).

The gated delta rule (models/qwen/ops/base.py) has two composed forms behind `QwenOps.gated_delta`: the per-token
recurrence (used for decode,
T == 1) and a chunked WY form (used for prefill) that does everything inside a 64-token chunk as batched matmuls
and carries the state across chunks, so a prompt costs O(T/64) sequential steps instead of O(T). The per-chunk
unit-triangular inverse is forward substitution, row by row (the Neumann product is the same matrix in exact
arithmetic and unusable in floating point when keys repeat). On lazy backends (MLX, tinygrad) the chunked form is
what makes prefill viable at all: the recurrence would build a T-step graph. Torch with Triton does not use it:
its fused kernel runs the recurrence itself over a whole prefill chunk (below).

## The static decode step

Prefill runs through `forward` with the functional, growing `Cache`. Decode then moves to `Decoder`
(`model.py`), whose state has shapes that never change: per attention layer a zero-padded KV buffer of `capacity`
positions (`ops.kv_write` puts the new token at `pos`, `ops.sdpa_static` attends over the whole buffer with an
additive mask from `arange > pos`, grouped-query heads folded into the matmul batch so nothing is repeated), per
DeltaNet layer the fixed-size `(conv, S)` pair, plus a 0-d device position and precomputed RoPE tables gathered by
`pos`. `Qwen35.decode_fn` builds the step as a pure function `fn(tok, pos, *flat_state) -> (logits, *flat_state)`
and `ops.capture` makes it fast:

- torch on CUDA: `CudaGraphStep` -- two warm-up runs on a side stream, capture against the argument tensors, then
  replay with `copy_` into the static inputs (skipped for the KV buffers, which `kv_write` mutates in place); a
  27B step becomes one graph launch instead of ~700 kernel launches. `capture_mode='static'` runs the same
  protocol without a graph, which is how it is tested on CPU. The garbage collector is held off for the length
  of a capture: a dropped model's graphs are destroyed when it gets to them, and a graph destroyed on a capturing
  stream invalidates the capture. A step whose state goes round as it is -- plain
  decode: the DeltaNet layers' 96 arrays, 150 MiB on the 27B -- is captured with that copy inside the graph
  (`Ops.capture_carrying`: the graph ends by writing the new state into its own inputs and hands those back, so
  the next call finds its arguments already in place). Copied in by the host they were 0.6 ms of launches before
  every token with nothing for the GPU to do meanwhile: 15.3 -> 15.0 ms a token (the copies themselves, now the
  graph's, are the other 0.3).
- MLX: `mx.compile` (the setitem index is a runtime input; verified).
- tinygrad: `TinyJit` over a step whose tables and state are buffers the jitted function closes over and carries in
  place, with the position a bound `Variable`, so `kv_write` is a symbolic-index write and the attention reads a
  symbolic-length window (see "The tinygrad backend" below).

`Decoder.step(tok)` moves one token id in and the logits out per token (`Decoder.verify` / `commit` are the
T = k + 1 variant used by speculative decoding, below; a commit moves the position at once and picks the state out
of the step's per-token outputs when the next step asks for it, which is after the draft head's launches rather
than before them); `snapshot()` / `restore()` are the
prefix-cache primitives (restore re-pads or re-captures across a capacity change); when the sequence reaches
`capacity` the buffers double and the step is re-captured. Attention reads the full buffer every step, so cost
tracks the power-of-two capacity, not the live length -- at 64 KB/token that is ~2 GB per step at 32k, fine
against 15 GB of weights. `test_parity.py::test_static_decode_parity` checks the step against the golden forward on
every backend, through a growth and a restore. `--functional` in `generate` selects the old path for comparison.

A captured step is bound to the buffers it was captured against, so a decoder in fresh buffers captures again: on
the 27B ~60 ms for the one-token step at every generation's first token, as much for each other shape or attention
window it reaches, 100-130 ms at a generation's first prompt-lookup round. On torch a decoder therefore leaves its
capacity buffers and its captured steps behind (`core/slab.py`: the model holds one `StepSlab`, the MTP head one for
its own steps); the next generation of that capacity prefills into the same buffers, its decoder finds them to be the
slab's, and runs the steps as they are. First-token latency on the 27B, before and after: a 22-token first turn 164
-> 90 ms, a follow-up that hits the prefix cache 156 -> 92, the same follow-up cold 180 -> 106; the lookup round's
stall is gone. What that costs is memory held between generations -- the KV buffers of one capacity (4.3 GiB at
131k positions, 8.1 at 262k) and the captured graphs' own pools (~1.5 GiB on the 27B) -- which
`model.drop_slab()` gives back; a generation at another capacity replaces the slab rather than adding to it, so pin
`--capacity`.

What is left of a short turn's first token after that is the eager prefill's fixed cost: some two thousand
operation launches whatever the length, ~55 ms on the 27B, for a dozen new tokens as for a hundred. A captured step
is one launch, so `--step-prefill-max N` (`generate(step_prefill_max=N)`) sends a prefill of up to N tokens -- a
short prompt, or what a cached conversation's follow-up adds -- through the decoder's 16-token step instead (the
path `Ops.static_prefill` backends always take): a 22-token turn's first token 94 -> 61 ms, the same for an 18-token
follow-up to a cached conversation; past about 48 tokens (by estimate: three steps) the eager forward wins. Off by
default: it is one more step shape to compile (~220 s for the 27B's, once; the shape `--lookup-k 15` verifies
with), and the step's bf16 arithmetic is not the eager forward's bit for bit.

Instrumentation: set `ops.taps = {}` and every `ops.tap(name, x)` in the model records a numpy copy (embedding,
each block's mixer output and block output, final norm, logits). Wrapping an `Ops` is the general mechanism --
a timing wrapper (force `eval` per op), a NaN-checking wrapper, a tracing wrapper that logs op/shape/dtype.

## Running the 27B models: `--quant`

Without `--quant` every weight is expanded to the compute dtype at load: ~55 GB for a 27B in bf16 (~110 GB in f32).
`--quant int8` / `--quant int4` keep the linear weights (and the embedding / lm_head) quantized on the device and
expand them per matmul, which is what makes 3.6-27B / 3.8-27B fit on ordinary hardware:

```bash
python -m omllm.local.entrypoints.generate --model qwen3.6:27b --quant int4 -p "..."      # ~15 GB of weights
python -m omllm.local.entrypoints.generate --model qwen3.6:27b --quant int8 -p "..."      # ~28 GB, essentially bf16 quality
python -m omllm.local.entrypoints.validate --model qwen3.5:0.8b --quant int8 -n 32        # quantized path vs llama-server
```

The scheme is asymmetric affine, one `(scale, bias)` per 64 inputs — MLX's `mx.quantize` layout — so Ollama tensor
blobs that are already MLX int4/int8 are re-packed bit-for-bit (no requantization), and on the MLX backend the
packed words go straight into `mx.quantized_matmul` (fused, no dequant traffic). GGUF k-quants are dequantized
to f32 and requantized, which adds a small error on top of the file's own quantization (int8 is lossless in
practice; int4-over-Q4_K_M is a double quantization — prefer int8 if it fits). Norms, `A`, `dt_bias`, the conv
kernel are never quantized. Projections that share an input are fused by the loader into one weight stacked
along the output dim (`model.FUSIONS`): `gate_up_proj`, attention `qkv_proj`, DeltaNet `in_proj_qkvz`, and the
two low-rank `in_proj_a` / `in_proj_b` as `in_proj_ab`, which is stored int8 whatever the model's width (Ollama
keeps them at source precision; int8 is effectively that, and cuBLAS took ~30 us per N=48 bf16 GEMM, 3 ms of
every step). 449 GEMV launches per step become 257, and the fused shapes stream better. The cache stores the fused
entries; the tuner enumerates the fused shapes.

On torch with CUDA, small-M matmuls against a `TorchQWeight` (decode and speculative verify, `triton_max_m`
tokens or fewer) go through `torch_triton.qlinear`: the packed codes are read once, dequantized in registers and
fed to `tl.dot`, so per-step traffic is the packed weight rather than a bf16 expansion of it. Prefill (large M)
is compute-bound and keeps dequant + cuBLAS. The kernel is verified against the dequant path under Triton's CPU
interpreter (`tests/test_torch_triton.py`) and drops into CUDA graphs like any other kernel. `TorchOps(triton=False)`
turns it off. Narrow projections (o_proj, down_proj, out_proj at N=5120, k/v_proj at N=1024) are split over K
across several programs with a float32 partial-sum reduction, so they fill the GPU; the launch configuration
per (N, K) comes from a tuned table when one is loaded (`entrypoints/tune` sweeps block sizes, warps, stages and
split factor on the actual GPU and writes JSON; `--triton-tuned FILE`, or `TorchOps(gemv_tuned=load_tuned(FILE))`,
loads it) and from a fill-the-GPU heuristic otherwise. `tune --draft-vocab N` adds the draft head's restricted
output head, a shape that exists only at run time; `--update` keeps a table's entries and tunes only what it lacks.
The tuner times by CUDA-graph replay and rotates through enough copies of each weight to overflow L2, so it measures
DRAM streaming -- what the decode step does -- rather than the cache-resident bandwidth a single weight timed in a
loop reports. Two formulations are swept per shape: the
tensor-core `_qlinear_kernel` (`tl.dot`, weight tile staged through shared memory) and `_qgemv_fma_kernel`
(`GemvConfig.fma`: plain FMAs reduced in registers, M <= 8, the way llama.cpp / exllama GEMVs work); the tuner keeps
whichever streams faster on the GPU at hand. Default tuning M is 4 (spec-3 verify).

The DeltaNet token step is one operation of the Qwen families' extension of the seam, `QwenOps.gdn_step` (l2-norm,
head broadcast, gate, recurrence, from the raw projections in their natural layout), which the model calls for T <=
`gdn_fused_max_t` tokens: decode and speculative verify (8) everywhere, and on torch with Triton any T, prefill
chunks included. There it is a single fused kernel per layer (models/qwen/ops/torchkernels.py, `gdn_step`): each
program keeps a `[dk, block_dv]` slice of one head's
state in registers for all T tokens and writes the outputs plus the final or per-token states. For decode that
replaces ~25 small kernels per layer (and the state's ~24 MB of round-trip traffic) with one, which matters because
the decode graph is otherwise ~2,500 nodes of a few microseconds each. For prefill it replaces the chunked form's
~1,000 launches per layer: the chain is serial, ~0.9 us a token, so a 4096-token chunk of the 27B's geometry is 4
ms a layer against 33, a 32k-token prompt prefills in 15 s instead of 26 (2,100 tok/s; two thirds of what is left
is the quantized linears), and a 20-token prompt's prefill is 70 ms instead of 410. It is the recurrence in
float32, exactly what decoding the same tokens one at a time computes; swapping it for the chunked form moves the
27B's outputs no more than re-chunking the same prefill does (bf16 through 64 layers is the noise floor: KL ~2e-3
nats either way). models/qwen/ops/tests/test_torch.py checks it against the composed reference and the float64
recurrence, under the interpreter and compiled.

On MLX the same step is a custom Metal kernel (models/qwen/ops/mlxmetal.py, behind `MlxQwenOps.gdn_step`): one
launch per layer,
a threadgroup per head and slice of 32 value columns with the `[dk, 32]` state tile in threadgroup memory for
all T tokens. `MlxOps.sdpa_static` uses `mx.fast.scaled_dot_product_attention` over the static buffer (GQA and
the boolean position mask native). Both are on when Metal is present (`MlxOps(metal=False)` forces the
references); models/qwen/ops/tests/test_mlxmetal.py and tests/test_mlx_metal.py check them against the references
on Apple silicon and are skipped elsewhere.

Inkling 2 on MLX is written and has not been run (INKLING.md, sections 7 and 9): every operation it adds is the
composed one over MLX's primitives, and its experts stay packed (`backends/mlx_microscaled.py`: the checkpoint's
bytes on the device, a few rows' experts decoded at a time by a table lookup). `tests/test_composed.py` runs each
composed operation on every backend that imports against the numpy reference, and the Inkling and drafter tests
take MLX in wherever it is installed.

What remains in the graph after the two kernels is glue -- norms, casts, gates, the attention prologue -- and
`--compile` (`TorchOps(compile=True)`) hands each step function to `torch.compile` (`Ops.compile_fn`) before it
is graph-captured, so inductor fuses that glue into a few generated kernels. The compiled step runs once eagerly first
(`_DeferredCompile`), which is when the Triton wrappers resolve their launch configurations, so dynamo then traces
straight-line code. Step functions take everything as arguments (tables, buffers), are built once per shape and cached
on the model, so every Decoder -- warm-up, each `generate`, the draft head's -- reuses the same compiled function
instead of re-tracing 64 layers (that re-trace was ~20 s a pop). Compiled and captured steps are specific to the buffer
capacity, so `--capacity` pins it (rounded up to a power of two) and the warm-up, every prompt and a server all share
the same steps; without it a warm-up sized for 8 tokens and a run sized for 512 compile twice. The first process pays
the full compile; with `--cache-dir`, `--warmup` then saves `torch.compiler` artifacts to
`<cache_dir>/torch-compile.bin` and later processes load them (checked on CPU: 21 s -> 4.6 s cold start on the synthetic
model; compiled speculative decode reproduces plain greedy exactly).

```bash
python -m omllm.local.entrypoints.tune --model qwen3.8:27b --quant int4 --out ./.cache/qwen/gemv-int4.json
python -m omllm.local.entrypoints.generate ... --triton-tuned ./.cache/qwen/gemv-int4.json
```

## Validate against llama.cpp

```bash
python validate.py --model qwen3.5:0.8b --show-blob     # prints the GGUF blob path
llama-server -m ~/.ollama/models/blobs/sha256-... --port 8080 -c 4096
python validate.py --model qwen3.5:0.8b -p "The capital of France is" -n 32 --dtype f32
```

It checks (1) tokenizer ids vs `/tokenize`, (2) our greedy tokens vs the server's, and (3) teacher-forces
the server's tokens through our model and compares log-softmax against the server's top-K pre-sampling
logprobs (`n_probs`) at every step. A layout bug (e.g. V-head order, q/gate split, RoPE style) shows up as
garbage from step 0; a numerics-only difference shows up as agreement for tens of tokens with small
|delta logprob|.

## What the loader normalises

The canonical parameter scheme is HF's layout with *effective* values (see the docstring in
`weights.py`). Things the GGUF source undoes/handles, because llama.cpp's converter did them:

* non-gated RMSNorm weights are stored as `1 + w` in GGUF (HF uses zero-centred weights) — the model
  always does plain `w * x`;
* `ssm_a` is `-exp(A_log)`;
* linear-attention V heads are stored in *tiled* order (`[G0v0, G1v0, ..., G0v1, ...]`) across
  `attn_qkv` (V rows), `attn_gate`, `ssm_beta`, `ssm_alpha`, `ssm_a`, `ssm_dt`, the conv V-channels and
  `ssm_out` columns — the source converts back to HF grouped order so q/k broadcast with `repeat_interleave`;
* MTP (`nextn_predict_layers`) blocks at the end are skipped; a missing `output.weight` means tied embeddings.

Ollama's newer tensor-blob format needs none of that (HF names, HF layout), only the `1 + w` and
`-exp(A_log)` normalisation and MLX affine dequant.

## Long contexts: attention that reads only what is in use

The KV buffers are allocated at `--capacity` positions, but a decode step's attention no longer reads all of them.
On torch with Triton, `sdpa_static` is a length-aware flash-decoding kernel (`torch_triton.attn_decode`): the
number of key blocks comes from `pos` at run time inside one fixed CUDA graph, 32 programs per kv head split the
sequence and their partial softmaxes are merged, so the cost follows the sequence and a capacity of 262144 costs
memory (64 KB per position: 17 GB for the 27B) and nothing else. Backends whose attention reads whatever buffer
it is given (`Ops.attn_bucketed`: MLX, torch without Triton) get the same effect by bucketing: the
`Decoder` captures a step per power-of-two window from 1024 up to the capacity and hands attention the slice
covering the positions in use, so crossing 4096 -> 8192 tokens is one cheap re-capture (an `mx.compile` trace on
MLX) rather than a bigger graph for every token. tinygrad slices the buffers to a symbolic length `pos + T`
instead, one capture for the whole capacity. Either way the captured / compiled steps are specific to the
capacity, so pin it (`--capacity`) to the longest context you will run instead of letting it grow, which
re-captures (and with `--compile` recompiles) at every doubling.

Prefill over a long prompt had the same problem at the other end: a chunk of T queries against L keys built a
[T, L] mask, which PyTorch's SDPA cannot flash-attend and which reaches gigabytes near the full context. On torch
with Triton, `sdpa` is a flash-attention forward with the KV offset (`torch_triton.attn_prefill`): causal with
`query i sees keys <= past + i`, key blocks above the diagonal never touched, GQA by index. On MLX the fast SDPA's
`'causal'` mask aligns bottom-right when there are more keys than queries, which is exactly that. Both kernels
are checked against the composed references under the Triton interpreter (`test_torch_triton.py`), and
`test_parity.py::test_attention_buckets` walks a sequence across four bucket boundaries against the golden.

Where the prefill's KV goes matters as much at the full window. Grown by a concatenation per chunk and then copied
into the decoder's capacity buffers, it was re-copied 64 times over a 262k-token prompt and held twice at the end,
and the 27B's full context did not fit a 32 GB card. On torch the token source now tells the prefill the decoder's
capacity (`Model.prefill(reserve=)`): from the second chunk on, keys and values are written in place into buffers of
that size (`Ops.kv_reserve`; the attention kernel reads the filled part where it is), and the decoder adopts them
without a copy -- the same values to the bit. With that, and with the prompt's hidden states kept only for a draft
source that reads them, 262k tokens prefill in 222 s and decode at 42 tok/s plain, 138 speculative, peaking at 24.0
and 27.8 GiB (NEXT.md 1.4).

## The tinygrad backend

Tier-2: fully functional, kept current with the submodule's revision, never the fastest. `--backend tinygrad` runs
on tinygrad's own NV runtime on the 5090 (`--device` picks another; the classic `CUDA` device does not load here,
its nvrtc being newer than the driver). Two facts about this tinygrad shape the backend: scheduling a graph eagerly
costs milliseconds of Python per graph and grows worse with its size, while a `TinyJit` replay is one queue
submission, microseconds per kernel. So nothing per token may be scheduled eagerly:

- The captured step holds its tables and state as buffers the jitted function closes over; a DeltaNet layer's new
  state is `assign`ed into the buffer it came from and `kv_write` writes in place, so the replay reads and writes
  fixed memory and the state outputs *are* those buffers. The position is a bound `Variable`: `kv_write` is a
  symbolic-index write and `sdpa_static` attends over `kbuf[:, :, :pos + T]`, a length-aware attention without a
  kernel (`attn_bucketed = False`). A decode step's token is a bound variable too, so its embedding is a slice. A
  step is captured once per process per shape and shared by every `Decoder`; speculative `commit`'s `stacked[m]`
  selections are copied into the held buffers by a small JIT with `m` bound.
- What the engine computes between steps -- sampling, the drafts and their probabilities, a round's acceptance --
  has one structure every time, so `TinygradOps.realized` captures those graphs too, keyed by the graph's structure
  with the buffers it reads as the JIT's inputs (random pool offsets and token ids are bound variables), realizing
  every live tensor interior to the graph along with it, as an eager realization would; `numpy()` reads its result
  through a CPU-mapped buffer. For the structures to recur, nothing in a graph may carry a fresh identity: `zeros`
  is a constant (tinygrad's buffer form is an allocation with a new id each time), and the random pool is refilled
  by a JIT. A greedy token is two replays; a speculative round about a dozen, with no eager scheduling at all.
- tinygrad's general indexing costs half a millisecond of Python per use and a round built over a hundred, so the
  hot ones are ops (`select` for a commit's per-token state, `gather_rows` for the sampler) that the backend
  implements as a shrink and a gather; `arange` is one realized buffer per size. A realization points the tensors
  sharing its graph at the result by scanning the live ones, as tinygrad does, but only those holding pending
  computation (the weights' slab views, most of what is live, are remembered and skipped).
- `Ops.materialize` (a no-op on torch) is called per layer in the forward and in the static step: on tinygrad it
  evaluates there, so a prefill's graph, its scheduling cost and the memory of its expanded weights stay bounded, and
  a step is captured as 64 small graphs rather than one huge one -- with no layer's output left pending for later
  layers' evaluations to recompute.
- A prompt goes through the captured step as well (`Ops.static_prefill`): `Decoder.prefill` runs the 16-token
  verify step over it chunk by chunk, the last chunk padded with its last token (pad positions are rewritten by the
  next step before anything attends to them), and a speculative decoder brings the draft head up the same way
  through the head's own step. The eager forward's scheduling cost ~0.3 s a layer, 42 s of a 47 s first token. A
  decoder exported before any step wrote it (a prefix hit, stored again) slices its padded KV's prefix rather than
  realizing the pad: a graph JIT's output is scratch its next replay overwrites, and a layer's K and V pads share one
  structure.
- Every JIT captures its first call (`_tg_jit`): tinygrad runs a function through once before capturing on the
  second, pure cost here since the inputs and held buffers are realized beforehand -- over a minute for the 16-token
  step, a quarter second per graph JIT. A decoder starting from nothing hands its states in as constants: its KV is
  left as the held buffer holds it (every position is written before it is read), and its DeltaNet states are
  filled by one JIT rather than a hundred eager kernels.
- Weights live in one slab buffer per layer as views (a step's submission takes one argument per buffer, and
  sixty-four layers of individual tensors are too many); every layer of a kind lays its weights out identically, so
  the eagerly scheduled graphs of a prefill are one template for all of them. A slab's views are made over an
  unallocated placeholder while its layer loads and re-pointed at the exact-size buffer the bytes are uploaded into
  at the first realization. Quantized codes stay packed as uint32 words, dequantized inside the matmul kernel for
  decode and verify and into a bf16 weight for prefill. The kernel's input rows are materialized first: left as an
  expression (a norm's scaling, the gate times the up projection), tinygrad folds it into the kernel and recomputes
  it for every output row, two to three times the kernel's time at four rows.
- tinygrad's heuristics leave the int4 GEMV at ~20 GB/s; `--compile` selects its kernel search (`BEAM`), which
  reaches ~1 TB/s (13.9 us for a 5120x5120 int4 GEMV on the 5090), once per kernel shape, persisted in tinygrad's
  cache database.
- This GPU has no resizable BAR, and tinygrad's NV runtime maps CPU-visible memory per eagerly compiled graph out of
  that 256 MiB, kept while its template is cached: tinygrad keys a graph's template by its structure, and the
  backend keeps offsets symbolic so structures recur, drops the template cache past a count, and captures steps
  once. Two tinygrad processes on the GPU share the budget, so run tests against it one process at a time (one of
  the reasons `test_parity.py` keeps it disabled by default: the others, and how to run it, are beside the switch
  there).
- A capture runs nothing -- tinygrad records what the capturing function schedules and runs it once the capture
  is over -- and no JIT may be captured inside another. So inside a step `copy` is one more lazy value of the
  step's, and nothing there may read a value on the host. A step's token arrives as a host value in one round (a
  prompt's, a commit's) and as a device value in the next (the one the round before sampled); the capture's slot
  is one kind, and the other is turned into it.
- A concatenation is a pad of each part and a sum, and a pad is pushed into what it pads: a part that still
  carries a division holds 0 / 0 outside its region, which this tinygrad's JIT compile fails to fold. Such a part
  is given storage of its own first (`TinygradOps._unpadded`).
- Experts stored in a microscaled float format (Inkling 2's) stay packed and are decoded by arithmetic on their
  bytes' bits, exactly: each expert once, from a slice of the stack, where code runs as it is built; each row's
  by a gather inside a captured step -- which tinygrad spells as a comparison against every expert but does not
  pay for 128 of them: 0.11 s for a token's eight rows of Inkling 2 Mini's gate and up experts on the CPU device,
  the time of those rows' own weights.
- A step's outputs are buffers its next run overwrites, and the engine reads what it wants of them in time -- which,
  where nothing runs until it is asked for, is no more than a graph. So before a step runs again, whatever still
  pends on its last outputs is computed, into storage of its own (`TinyJitStep._settle_readers`): a draft's
  probability under the head, read a few drafts later, was the last draft's row's (spec/tests/test_lookup.py's
  test of several lengths).
- A uniform draw is a slice of a pool at an offset bound to a variable named by the draw's size, and several of
  one size held together now get names apart: two of one name in one graph were one draw, silently, and a run of
  sampled drafts, which takes its noise a row a draft, drew every draft with one row (the same file's test of
  runs).
- A graph JIT's outputs are scratch too, which suited a round's values and not a forward's: run as it is built, a
  forward meets the same graph again with the last one's values still live -- layers of a kind are one structure,
  and Inkling 2 runs its looped layers three times a token and reads the block sums of the pass before -- and its
  logits were wrong from the third pass on. What `realized` computes now lands in buffers allocated for the call
  and handed to the JIT to write; only a view of a buffer, read or copied at once, still lands in scratch.
- The decoder's commit of a verify step, one captured call elsewhere, has nothing but state to hand back and runs
  as it is built: its picks at the kept count are plain shrinks (`select_at`, `kv_take`), which the step they go
  to copies into its held buffers -- the per-token ones by the JIT with the count bound, the window of keys an
  Inkling 2 local layer keeps by a graph scheduled eagerly a round.
- A draft model's functions are captured as steps are: the write of a step's rows into the block drafter's memory
  is one in every respect, and its block's drafts a function of one token, its sampler's arguments between the
  position and the tables -- one of which that is not the array last given (a sampled round's noise) is copied in.
- A layer of sublayers (Inkling 2's) hands `materialize` its residual stream with its state, as a block does its
  output: left pending, the stream was computed again by every later layer's evaluation, and a static decode of the
  synthetic checkpoint that takes a minute and a half had not finished in eighteen.
- A parameter larger than a slab is a slab by itself: Inkling 2 Mini's embedding at float32 is 1.9 GB.

Measured on the 27B at int4 on the 5090 with a 20-token prompt (the `generate` command under "Serving" with
`--backend tinygrad`, capacity 131072): the first `--compile` run's warm-up adds ~10 minutes of kernel search, later
ones are ~3 minutes of capture (the 16-token prefill step is most of it: tinygrad's eager path costs ~20 ms a kernel
while a step is captured); the first token takes 3-5 s; greedy decode with tinygrad's heuristic kernels runs at
2.6 tok/s, and speculative decoding with the searched kernels at 38 tok/s over an 11.8k-token generation (3.26
tokens a round at 75% acceptance, ~85 ms a round; ~72 ms a round and 48 tok/s early in one, before the attention
window grows), against ~170 tok/s on torch. Correctness is the parity suite's. Of an early round, 33 ms is the GPU
(the M=4 int4 GEMV runs at 700-780 GB/s against 1.2 TB/s at M=1; `TinyJitStep.DEFAULT_BEAM` 2 gains ~5% for
several times the search), ~10 ms the step replays' submission, ~13 ms the graph JITs' calls at ~1 ms each, and
the rest the engine's Python between them.

Those numbers are from before 2026-11-23, when a graph JIT's results became buffers of their own and a step's
pending readers came to be computed before it runs again (above): neither has been timed on the GPU. What was run
that day was the CPU device (`DEV=CPU`), against the submodule's revision, with the backend taken out of
`DISABLED_BACKENDS`: the parity, composed-operation, sampler, prefix and prompt-lookup tests, and Inkling 2's and
its drafter's with tinygrad the only backend beside numpy, pass; and the released Inkling 2 Mini at float32 gives
torch's tokens -- through the forward as it is built (torch's logits to 5e-5; eight to eleven minutes for a
five-token prompt), through the static decoder (six minutes to the first token, ten seconds a token) and with its
draft model -- in 60 GiB of host memory (INKLING.md, section 7).

## fp8 KV cache

`--kv-dtype fp8` (torch; `TorchOps(kv_dtype='fp8')`) keeps the attention layers' KV as e4m3 codes with one float32
scale per position and kv head instead of bf16: 32 KB per position on the 27B instead of 64, so the full 262144
window is 8.6 GB instead of 17 (which does not fit beside the weights on a 32 GB card at all) and a prefix
snapshot of a full-context conversation is 8.6 GB rather than 17, and the decode
attention streams half the bytes at long contexts. It is a launch-time choice -- quality (bf16, the default) or
memory -- and `kl --kv-dtype fp8` puts a number on what it costs on your text.

The KV state became a backend-defined tuple for this (`Ops.kv_arity`, `kv_new` / `kv_concat` / `kv_slice` /
`kv_pad` / `kv_write_state` / `sdpa_state` / `sdpa_static_state`): (k, v) by default, four arrays on torch at fp8,
and model code never looks inside. Both Triton attention kernels take an `FP8` mode (codes dequantised on load,
the score column scaled by the key's scale, the value row by its own), verified exact against the composed
references on dequantised buffers and, without Triton, a dequantising fallback keeps the mode runnable anywhere.
Prefix snapshots carry their format and convert on the way in (`kv_adapt`): a bf16 snapshot resumed by an fp8
server is quantised, an fp8 one resumed by a bf16 server is dequantised, so flipping the flag between launches
does not lose the cache. MLX stays bf16 (no fp8 there, and the memory is not the constraint).

## Speculative decoding (MTP)

(`--spec` drafts with whatever draft model a checkpoint carries -- which draft source goes with which is a table,
`spec/registry.py`. This section is Qwen's head. Inkling 2's is a block drafter of another kind entirely, with its
own way of deciding how many drafts a round is worth: INKLING.md, sections 4.7 and 8. The round below -- verify in
one step, accept, commit -- is the same for both.)

The 27B checkpoints carry a one-layer multi-token-prediction head (`blk.64` / `nextn.*` in the GGUF, `mtp.*` in
HF; `nextn_predict_layers = 1`). `MtpHead` implements it: `rmsnorm(embed(x_{p+1}))` and `rmsnorm(h_p)` (the
target's final-normed hidden at p) concatenated -- embedding first -- through `fc`, one full-attention block with
the text geometry and its own KV, a final norm, the target's `lm_head`. It predicts the token at p+2 and
recurses on its own normed output.

A round (`decode/tokens.py`, with the head as `models/qwen/spec/mtp.py`'s draft source) is: draft k tokens (the first
from the head's last refreshed entry, the rest by recursion), each *sampled* from the draft head's warped distribution
q; verify `[pending, d_1..d_k]` in a single captured T = k + 1 target step; rejection-sample (`speculative_accept`):
draft i is accepted with probability min(1, p_i(d_i) / q_i(d_i)) where p is the target's equally-warped
distribution, the first rejected position emits a draw from the residual max(0, p - q), and if every draft survives
the last row is drawn plainly. Then the terminators decide where the round ends, and the commit keeps exactly that
and refreshes the draft head over the committed positions with the target's true hidden states (one captured
T = k + 1 draft step). The output distribution is exactly the target's (the speculative-sampling theorem;
`test_sampler.py` checks it empirically) and the per-draft acceptance is sum(min(p, q)) = 1 - TV(p, q) rather than
p(argmax q) -- the same thing for greedy, where every distribution is one-hot, and typically 10-20 points more when
sampling. (Greedy does not run that step at all: with one-hot rows it is "keep a draft iff it is its row's first
maximum, and correct with that maximum", three operations on k + 1 numbers where the general step is thirty on
k + 1 vocabulary-wide rows.) All of it runs on the device; the round still has one host sync (accept flags, corrections,
drafts) -- and, with several draft lengths, the head's confidence in its drafts (below).
Rollback costs nothing: the KV buffers are masked by position and the verify step returns the DeltaNet state after
every token, so the state after the accepted prefix is a slice.

```bash
python -m omllm.local.entrypoints.generate --model qwen3.8:27b --quant int4 --spec 7 -p "..."
python -m omllm.local.entrypoints.generate --model qwen3.8:27b --quant int4 --spec 5,9,15 --preset thinking -p "..."
```

`--draft-vocab N` drafts with the output head restricted to the first N token ids (ninfer's `--lm-head-draft`):
Qwen's BPE ids are roughly in merge-frequency order, so 32-64k of the 248k cover almost every token the target
picks, and the draft head's steps each drop a 636 MB matmul to a fraction of that. Verify
always uses the full head, so drafting from a subset can only lower acceptance, never correctness.

How many drafts a round is worth depends on what is being written: of fifteen drafts the 27B's target keeps 3 in
prose, 5-6 in new code or reasoning and 11 in a file being rewritten, and a draft costs 0.7 ms of a ~17 ms round
whether it is kept or not (0.4 for the head's step, the rest a row of the verify step and of the refresh). So no one
length suits everything, and `--spec 5,9,15` gives the head several: a round drafts to the shortest and goes on to
each next one while the head still believes itself -- while the product of the probabilities it gave its drafts
holds at `--spec-confidence` (0.9). The read is taken two drafts short of each length, over the drafts before those
(`Ops.numpy_later`: a copy queued behind them and an event to wait on), so the GPU is drafting the last two while
the host decides and, if the round stops there, launches the verify step; read at the length itself, every round
that stopped idled the GPU for that launch, 0.8 ms. Each length is a verify step and a head refresh to compile, and
a round drafts to a length whose step has not been built before anything else, so `--warmup` compiles them all.
Tokens a second on the 27B (int4, compiled, the 5090; 400 tokens each):

| output                                   | `--spec 3` | `--spec 7` | `--spec 15` | `--spec 5,9,15` |
|------------------------------------------|------------|------------|-------------|-----------------|
| prose (an explanation)                   | 157        | 162        | 128         | 203 †           |
| new code (an LRU cache class)            | 210        | 268        | 229         | 259             |
| new code (a duration parser)             | 200        | 280        | 260         | 272             |
| a file rewritten with one rename         | 223        | 348        | 428         | 465             |
| reasoning (a counting problem)           | 194        | 223        | 208         | 220             |
| reasoning (a word problem)               | 175        | 193        | 157         | 206 †           |
| code, sampled (t 0.7, top-p 0.8, top-k 20) | 196      | 234        | 196         | 221 †           |
| prose, sampled                           | 158        | 180        | 132         | 154 †           |

† not the text the other columns wrote: greedy output can part ways between configurations at a bf16 near-tie (the
verify step's shape is part of the arithmetic), and a sampled one always does (the drafts drawn move the generator).
On the same text, 7 is the better single length than 3 everywhere (+22% over the eight rows), and the several are
within 3% of it on new code and reasoning and a third faster where the output copies its context. That is as far as
choosing a length goes with this head: it is an optimist (when it puts 0.85 on seven drafts together, the target
keeps all seven a little over half the time), and every rule tried on per-position traces -- its confidence at any
thresholds and lengths, what the last round kept, an expected-tokens estimate -- lands within 2% of the others,
1.3x `--spec 3`, where knowing the answer would be 1.5x (NEXT.md 2.3).

A run of drafts is one captured call (`MtpDraftSource._stage_fn`, where the backend has `Ops.capture_sampling`):
draw, step the head on the draw, draw again, with the sampler's noise and its settings (temperature, top-p, min-p)
as arguments, so one graph serves every request whose sampler has the same shape. Launched one at a time a draft
was the head's step and two dozen small sampling operations greedy, forty sampled, and that kept the host busier
than the GPU: 0.35 and 0.63 ms of launches a draft against 0.38 and 0.52 ms of GPU work. (And each step's position
was made with `torch.tensor(v, device=...)`, a blocking copy that waited for the step before it, so the host could
not get ahead: 1.3 ms of a seven-draft round, by itself.) A round at seven drafts went from 21.2 to 19.9 ms greedy
and 22.7 to 21.0 sampled on an idle host; with the host's cores busy (30 runnable on 48) the one-at-a-time loop ran
20.7-22.8 and 23.3-26.0 ms where the captured runs stay at 19.8-20.1 and 21.0-21.3.

`--lookup N --lookup-k K` drafts by prompt lookup first (`spec/lookup.py`): when the last N tokens occurred earlier
in the context, the K tokens that followed them there are the draft (point masses, so the same rejection step
applies), else the head drafts. On a file rewrite it is 5x plain decode on qwen3.5:4b (no MTP head, K = 7); on the
27B, over the head, 612 tok/s at K = 15 (19.6 ms a round) against the head's own 223 at three drafts, 348 at seven
and 465 at `--spec 5,9,15` (at the head's K it loses; NEXT.md 1.1 has the table by K, read before the rounds were
this fast: 523 at K = 15 then). K + 1 rows go through one verify step, compiled once per K. Away from a pure copy, with
N = 6 and K = 15: +47% on a rewrite that comments every method, +14% on tests written for the file, -3% on prose about
it
-- the cost there being ~0.1 s at a generation's first lookup round (its decoder's first use of the wider step), not
the missed drafts.

`Sampler` does temperature / top-k / top-p / min-p on the device, as `Ops` calls over the logits (top-k, then
top-p/min-p among the candidates, then a Gumbel-max draw); presence and frequency penalties are a logit processor
(`decode/processors.py`) that counts the observed tokens on the device, exactly per verify row under speculation. A
decode step moves one token id off the device and a speculative round moves 2k+1 of them instead of a 4 MB logits
block. `--preset thinking` and `non-thinking` are Qwen's published settings; `test_sampler.py` checks the draws
against the exact distribution on every backend. `test_parity.py::test_spec_decode_parity` checks that speculative
decoding reproduces greedy decoding exactly on every backend, with the real head and with oracle drafts corrupted
at each index so every acceptance length is exercised.

## Prefix snapshots

An agent loop's next request is almost always the previous one plus the answer plus a tool result. With
`--prefix-cache` (`generate(..., prefix_cache=PrefixCache(...))`) the state is snapshotted after every prompt and
after every generation under its token ids, and a request resumes from the longest snapshot whose tokens are an
exact prefix of its own, prefilling only the rest. A snapshot is the functional `Cache` (exact-length KV for the 16
attention layers, the fixed-size DeltaNet states), the target's logits and final-normed hidden state at the
boundary, and the draft head's KV when the MTP head is loaded, so a resumed request needs nothing recomputed --
speculative decoding picks up its draft head where it left off. For a hybrid model this whole-snapshot matching is
the only reuse there is: the DeltaNet state cannot be rewound, so snapshots are taken at request boundaries and
matched whole.

States at request boundaries are prefixes of nothing but the same conversation continued. A second session with
the same system prompt and tool block, or a harness that rewrote a late turn, shares only the start of an earlier
prompt, and would start cold. `--prefill-checkpoints N` (`generate(..., prefill_checkpoints=N)`) keeps up to N
states from inside each prefill as well -- after its 1st, 2nd, 4th, 8th ... chunk of `--prefill-chunk` tokens, the
only places a state can be had: geometric, so a request re-prefills less than half of what it shares (beyond the
first chunk) from a bounded number of states. They are ordinary entries of the cache, complete and independent, put
in before the prompt's own and so the first demoted. On the 27B, two sessions sharing a 20k-token system prompt:
the second reaches its first token in 1.8 s instead of 8.1 (16,384 tokens resumed), and with a 6k one in 0.97 s
instead of 2.4; taking the checkpoints cost the first session 0.1 s, and the output is the cold run's. Off by default
because of what they weigh: 288, 426 and 703 MiB for the states at 4096, 8192 and 16,384 tokens, each with its own
copy of the KV so far (sharing it between nested states is NEXT.md 1.2's remainder).

Two tiers with byte budgets (`--cache-device-mib`, `--cache-host-mib`): LRU on the device, eviction demotes to
host memory (pinned on torch/CUDA: `Ops.to_host` / `from_host`), a hit promotes back. A 27B snapshot is ~150 MB of
DeltaNet state plus 64 KB per token of KV; at 30k tokens that is ~2.1 GB, about a second across PCIe.

Matching is on token ids, exactly. A harness must keep the ids it was given rather than re-tokenise text (BPE is
not idempotent across a turn boundary), and anything that rewrites earlier turns -- stripping reasoning blocks
from previous assistant messages, which Qwen's chat template does by default; editing history -- breaks the
prefix. `--follow-up TEXT` in `generate` demonstrates a second turn built from the first turn's ids and prints how
much was reused. `tests/test_prefix.py` checks, on every backend, that a resumed follow-up produces exactly what a
cold run over the full prompt produces (plain and speculative), plus demotion, promotion and eviction.

## Tool calls that are always well-formed

With tools in the request, every `<tool_call>` the model opens is decoded under a grammar (`grammar.py`): the
tokens that follow are restricted to those that keep the text a valid prefix of
`{"name": <a declared function>, "arguments": <JSON matching that function's parameters>}` followed by the
closing tag, so a call that comes back names a real tool and carries arguments of the declared types with every
required key present -- no more silently dropped malformed calls. `tool_choice` rides on the same machinery:
`"none"` forbids opening a call, `"required"` or a named function forces one as soon as the model is out of its
reasoning block. Supported schema features: object (properties, required, additionalProperties), string (enum),
integer, number, boolean, null, array (items), anyOf / oneOf, const, and untyped values.

The grammar is a byte-level prefix acceptor (a small NFA over immutable frames, so states are hashable) and a
byte trie over the vocabulary; the allowed tokens in a state are the trie's complete tokens reachable while the
acceptor stays alive, memoised per state, with the "inside a free string" state short-circuited to a precomputed
set of plain tokens plus a walk over only the tokens containing a quote, a backslash or a control byte. The
`Sampler` applies the set as a logit mask, and under speculative decoding every verify row gets the mask for its
own position: a draft that breaks the grammar has zero target probability there and is rejected like any other
mismatch, the correction coming from the masked distribution, so the output distribution is exactly the masked
target's. Detection is on bytes, so it works whether `<tool_call>` is one token or several. Streaming delivers a
call's head (id, name) as soon as the name is known and then the arguments' JSON text in pieces, the OpenAI delta
shape, instead of holding the call until its closing tag. `test_grammar.py` fuzzes the masks (random walks always
end in a valid call) and runs the synthetic model -- random weights -- through the Engine with `tool_choice:
required`: valid calls come out, with and without speculative decoding, because the grammar leaves no other
choice.

JSON mode is the same machinery pointed at the content instead of a call: `response_format` `json_object` or
`json_schema` (without tools) constrains the text after the reasoning block to one JSON value of the schema and
then the end of turn, so `json.loads` on the content cannot fail. Tools take precedence when both are given.

`entrypoints/agent` is a small local agent for exercising all of this end to end: a tool loop (shell with a
y/N prompt, read / write file, list_dir, grep over a working directory) driving the server over the OpenAI
protocol, printing per turn what the server reported -- prompt tokens, how many the prefix cache reused, time --
which is how to see that an agent loop stays warm across turns:

```bash
python -m omllm.local.entrypoints.agent --url http://localhost:8000 --cwd ~/src/thing \
    "Find where the config is parsed and add a --verbose flag"
```

## Serving

`entrypoints/serve` puts a model behind an OpenAI chat-completions endpoint (`serving.py`):

```bash
python -m omllm.local.entrypoints.serve --model qwen3.8:27b --quant int4 --spec 5,9,15 --draft-vocab 65536 \
    --compile --warmup --cache-dir ./.cache/qwen --triton-tuned ./.cache/qwen/gemv-int4.json --port 8000
curl -N http://127.0.0.1:8000/v1/chat/completions -H 'Content-Type: application/json' \
    -d '{"messages": [{"role": "user", "content": "Why is the sky blue?"}], "stream": true}'
```

`Engine` owns the model, its compiled steps, the prefix cache and one worker thread; a bounded queue in front
(`--max-queue`, 503 beyond it) is the admission control one user needs. A request is rendered with `chat.render_chat`
in the checkpoint's chat format (below) -- system prompt, tool schemas in the `# Tools` block, assistant turns with
`<think>` reasoning / content / `<tool_call>` blocks, tool results as `<tool_response>` blocks -- tokenised, resumed
from the longest cached prefix,
generated, and parsed back (`chat.parse_output`, incrementally `chat.StreamParser`) into `content`,
`reasoning_content` and `tool_calls`. Streaming is SSE chunks with those as deltas; `finish_reason` is `stop`,
`length` or `tool_calls`; `usage.prompt_tokens_reused` reports the cache. Sampling comes from `--preset` (Qwen's
thinking preset by default) with per-request overrides (`temperature`, `top_p`, `top_k`, `min_p`, penalties,
`seed`, `max_tokens`, `stop`, `chat_template_kwargs.enable_thinking`). A streaming client that disconnects is
noticed on the next write and the generation stops at its next round; long prompts prefill in `--prefill-chunk`
pieces. `GET /health` reports counts and cache stats; `--client TEXT` sends one streaming request to a running
server.

**Reasoning effort.** qwen3.8's chat template takes a `reasoning_effort` -- `low`, `medium` or `xhigh`, its default
-- and with thinking on renders it as one instruction at the head of the system turn (none at `medium`); the 27B
answers to it strongly. A request sets it as OpenAI clients do (`"reasoning_effort": "low"`, or inside
`chat_template_kwargs`); `--reasoning-effort` sets what a request that names none gets, and without the flag that is
the template's own default, `xhigh`. OpenAI's other names map to the nearest level (`minimal` -> `low`, `high` and
`max` -> `xhigh`), `none` turns thinking off, and anything else is a 400. A checkpoint whose template has no such
switch (qwen3.5) is rendered as before whatever is asked (`takes_reasoning_effort`, models/qwen/serve/templates.py,
says which it is).
`generate --think --reasoning-effort LEVEL` and `agent --reasoning-effort LEVEL` reach the same thing. Before this
existed the 27B was in effect always served at `medium`: no instruction was rendered.

**The chat format is the checkpoint's own.** How a conversation is written and an answer read is a chat protocol
(`serve/protocols.py`), which the engine is written against and picks by what the checkpoint's tokenizer has
(`serve/registry.py`): Inkling 2's framed messages for a tokenizer with its markers (INKLING.md), ChatML for the
rest. For ChatML, a checkpoint carries a chat template, and the format it describes is
the one the model was trained on; `models/qwen/serve/chat.py` knows three (`ChatFormat`) and the engine takes the
checkpoint's (`chat_format_for`, by what the template is seen to contain; `--chat-format` overrides):

- `qwen3.5` and `qwen3.8`: tools described under "You have access to the following functions", the system message
  after them; a tool call written as `<function=name>` with one `<parameter=key>` block per argument inside
  `<tool_call>` -- a string argument as raw text, anything else as JSON; a `<think>` block in every assistant turn
  that keeps its reasoning, empty or not; and the generation prompt ending with the opened `<think>` when thinking is
  on (so the model reasons rather than deciding whether to: left to open the block itself, the 27B answered one of
  three test questions with no reasoning at all; `--no-open-think` is that old behaviour). The two differ in how
  the history's reasoning is kept and in qwen3.5 writing a boolean or null argument as Python does.
- `legacy`: the older Qwen format -- tool calls as `{"name": ..., "arguments": {...}}` JSON -- which a checkpoint
  without a template gets, and which was the only one here until 2026-11-14.

All of it follows the format: `render_chat`, the tool grammar (`constrain/grammar.py`, which holds a call to declared
functions, declared parameters, required ones present and values of their schemas in either syntax),
`parse_output` and `StreamParser` (a parameter's text becomes a value by its schema; streamed arguments are still
JSON pieces that concatenate to what the unstreamed call carries), and the memoised ids of assistant turns.
`models/qwen/serve/tests/oracle.py` is the check: it renders the checkpoint's own template with Jinja, as a black box,
beside `render_chat` over a dozen conversation shapes (tools, calls of every argument type, results, reasoning in the
history, thinking on and off, every reasoning effort) and exits non-zero on any difference -- qwen3.8:27b and
qwen3.5:4b both agree character for character. Where this code departs on purpose: `preserve_thinking` (below), a
system message after the first turn (rendered; the templates refuse it), and reasoning found inside a message's
content (split out).

`tests/agent_eval.py` is the other kind of check: small tasks through the agent loop with the result on disk
verified (twelve file tasks, five exact copies of files that are hard to quote), for comparing two servers. Old
format against new it shows no difference in task success -- 24 of 24 both on the twelve, 7 and 5 of 10 on the
copies (7 for the new one too, once the agent's `read_file` returned whole files as they are), failing alike on the
model's own copying slips -- so what the checkpoints' format is known to buy is what
was measured elsewhere: reasoning that actually happens when the block is opened, and arguments as raw text, which
prompt-lookup drafts at 11 tokens a round where the tool result is raw text too (NEXT.md 0 and 1.1).

Two choices keep the prefix cache hitting across an agent's turns. Reasoning is preserved in every rendered turn
(`preserve_thinking`; `--strip-thinking` restores the stock template's behaviour, which rewrites the history each
turn), and the ids of every answer the server produced are memoised under the exact assistant-turn string it renders
to and substituted when that turn comes back in a later request, so a follow-up's ids are an exact extension of
the earlier request's ids plus its answer's -- BPE re-tokenisation of generated text would not guarantee that.
`models/qwen/serve/tests/test_chat.py` covers rendering and parsing; `tests/test_serve.py` runs the server end to end on
the synthetic model (non-streaming, streaming, a follow-up reusing the prefix, tools, stop sequences, cancellation, the
queue limit).

## Where to go next (in order)

1. **Length-bucketed draft-head KV and int8 KV** -- the draft head's buffers could bucket like the target's, and
   int8 with the same scales is the other half-size option where fp8 is unavailable.
2. **Batching** — the static step is batch-1 by construction; a second concurrent conversation would want
   B > 1 buffers and a scheduler in `Engine`, which is a different engine.

What is left of Inkling 2 is in INKLING.md, section 9.

MoE variants (`qwen35moe`) and the vision tower are deliberately not supported, and the server speaks OpenAI chat
completions only: an Anthropic messages dialect will not be added (NEXT.md, non-goals).
