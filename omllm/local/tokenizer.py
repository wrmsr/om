# ruff: noqa: N803 N806 N812
"""
Byte-level BPE tokenizer for Qwen (GPT-2 style), built from a GGUF's `tokenizer.ggml.*` metadata, an HF
`tokenizer.json`, or a rank-based `tiktoken.model` file. Only dependency: `regex` (for \\p{L} classes).

Matches llama.cpp's `LLAMA_VOCAB_PRE_TYPE_QWEN35` / `QWEN2` pre-tokenizers and Qwen4's tiktoken vocabulary.
"""
import base64
import functools
import heapq
import json
import typing as ta

import regex

from omcore import check


##


PRE_REGEX = {
    'qwen2': (
        r"(?i:'s|'t|'re|'ve|'m|'ll|'d)|"
        r"[^\r\n\p{L}\p{N}]?\p{L}+|"
        r"\p{N}|"
        r" ?[^\s\p{L}\p{N}]+[\r\n]*|"
        r"\s*[\r\n]+|"
        r"\s+(?!\S)|"
        r"\s+"
    ),
    'qwen35': (
        r"(?i:'s|'t|'re|'ve|'m|'ll|'d)|"
        r"[^\r\n\p{L}\p{N}]?[\p{L}\p{M}]+|"
        r"\p{N}|"
        r" ?[^\s\p{L}\p{M}\p{N}]+[\r\n]*|"
        r"\s*[\r\n]+|"
        r"\s+(?!\S)|"
        r"\s+"
    ),
    # Inkling 2's split pattern, as its tokenizer.json has it (cased runs, numbers three digits at a time)
    'inkling2': (
        r"[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}]*[\p{Ll}\p{Lm}\p{Lo}\p{M}]+(?i:'s|'t|'re|'ve|'m|'ll|'d)?|"
        r"[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}]+[\p{Ll}\p{Lm}\p{Lo}\p{M}]*(?i:'s|'t|'re|'ve|'m|'ll|'d)?|"
        r"\p{N}{1,3}|"
        r" ?[^\s\p{L}\p{N}]+[\r\n/]*|"
        r"\s*[\r\n]+|"
        r"\s+(?!\S)|"
        r"\s+"
    ),
}

# GGUF token types (gguf.TokenType)
TT_NORMAL = 1
TT_UNKNOWN = 2
TT_CONTROL = 3
TT_USER_DEFINED = 4
TT_UNUSED = 5
TT_BYTE = 6


@functools.lru_cache(maxsize=1)
def bytes_to_unicode() -> dict[int, str]:
    bs = [
        *range(ord('!'), ord('~') + 1),
        *range(ord('¡'), ord('¬') + 1),
        *range(ord('®'), ord('ÿ') + 1),
    ]
    cs = bs[:]
    n = 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return dict(zip(bs, [chr(c) for c in cs]))


@functools.lru_cache(maxsize=1)
def _latin1_to_b2u_table() -> dict[int, str]:
    return bytes_to_unicode()


class Tokenizer:
    def __init__(
            self,
            tokens: list[str],
            merges: list[tuple[str, str]],
            special: dict[str, int],
            pre: str = 'qwen35',
            eos_id: int | None = None,
            bos_id: int | None = None,
            add_bos: bool = False,
            chat_template: str | None = None,
            ignore_merges: bool = False,
            *,
            pre_pattern: str | None = None,
            tiktoken_ranks: dict[bytes, int] | None = None,
            tokenizer_class: str | None = None,
    ) -> None:
        """
        `ignore_merges`: a pre-tokenized word that is a token as it stands is that token, whatever the merges would
        make of it (tokenizer.json's BPE option of the same name: vocabularies converted from tiktoken have it).
        `tiktoken_ranks`: byte-string -> rank map from a `tiktoken.model` file; when set, plain text uses rank-based
        byte-level BPE directly over UTF-8 bytes (leftmost lowest-rank pair merge) instead of explicit merge pairs.
        """

        super().__init__()

        self.tokens = tokens
        self.vocab = {t: i for i, t in enumerate(tokens)}
        self.ranks = {pair: i for i, pair in enumerate(merges)}
        self.special = special  # literal text -> id (control / user-defined tokens)
        self.special_ids = set(special.values())
        self.pre = pre
        self.pattern = regex.compile(pre_pattern if pre_pattern is not None else PRE_REGEX[pre])
        self.eos_id = eos_id
        self.bos_id = bos_id
        self.add_bos = add_bos
        self.chat_template = chat_template
        self.ignore_merges = ignore_merges
        self.tokenizer_class = tokenizer_class
        self._tiktoken_ranks = tiktoken_ranks
        self._tiktoken_cache: dict[bytes, tuple[int, ...]] = {}
        b2u = bytes_to_unicode()
        self.b2u = b2u
        self.u2b = {v: k for k, v in b2u.items()}
        if special:
            alts = sorted(special.keys(), key=len, reverse=True)
            self.special_re: regex.Pattern | None = regex.compile('(' + '|'.join(regex.escape(s) for s in alts) + ')')
        else:
            self.special_re = None
        self._cache: dict[str, tuple[str, ...]] = {}

    # construction

    @classmethod
    def from_spec(cls, spec: dict) -> Tokenizer:
        kind = spec['kind']
        if kind == 'gguf':
            return cls.from_gguf_spec(spec)
        if kind == 'tiktoken':
            src = spec['tiktoken_ranks'] if spec.get('tiktoken_ranks') is not None else spec['tiktoken_path']
            return cls.from_tiktoken(
                src,
                spec.get('tokenizer_config'),
                spec.get('eos_id'),
                pre=spec.get('pre'),
                chat_template=spec.get('chat_template'),
            )
        if kind == 'tekken':
            src = spec['tekken_json'] if spec.get('tekken_json') is not None else spec['tekken_path']
            return cls.from_tekken(
                src,
                eos_id=spec.get('eos_id'),
                chat_template=spec.get('chat_template'),
            )
        return cls.from_hf(
            spec['tokenizer_json'],
            spec.get('tokenizer_config'),
            spec.get('eos_id'),
            pre=spec.get('pre'),
            chat_template=spec.get('chat_template'),
        )

    @classmethod
    def from_gguf_spec(cls, spec: dict) -> Tokenizer:
        check.arg(spec['model'] == 'gpt2', f"unsupported tokenizer model {spec['model']!r}")
        tokens = spec['tokens']
        types = spec['token_type'] or [TT_NORMAL] * len(tokens)
        merges = [tuple(m.split(' ', 1)) for m in spec['merges']]
        special = {
            t: i
            for i, (t, ty) in enumerate(zip(tokens, types))
            if ty in (TT_CONTROL, TT_USER_DEFINED)
        }
        pre = spec.get('pre') or 'qwen2'
        if pre not in PRE_REGEX:
            pre = 'qwen35' if len(tokens) > 200_000 else 'qwen2'
        return cls(
            tokens,
            merges,
            special,
            pre=pre,
            eos_id=spec.get('eos_id'),
            bos_id=spec.get('bos_id'),
            add_bos=bool(spec.get('add_bos')),
            chat_template=spec.get('chat_template'),
            ignore_merges=bool(spec.get('ignore_merges')),  # (not a field of a GGUF: its source's to say)
        )

    @classmethod
    def from_hf(
            cls,
            tj: dict,
            tcfg: dict | None = None,
            eos_id: int | None = None,
            *,
            pre: str | None = None,
            chat_template: str | None = None,
    ) -> Tokenizer:
        """
        `pre`: the pre-tokenizer (a `PRE_REGEX` name) when the source knows it; None picks it by the pattern
        tokenizer.json ships, 'qwen35' when that is none of them. `chat_template`: the checkpoint's, when it is kept
        outside tokenizer_config.json.
        """

        model = tj['model']
        check.state(model.get('type') == 'BPE')
        vocab: dict[str, int] = model['vocab']
        n = max(vocab.values()) + 1
        tokens = [''] * n
        for t, i in vocab.items():
            tokens[i] = t
        special = {}
        for at in tj.get('added_tokens', []):
            i = at['id']
            if i >= len(tokens):
                tokens.extend([''] * (i + 1 - len(tokens)))
            tokens[i] = at['content']
            special[at['content']] = i
        merges = []
        for m in model['merges']:
            merges.append(tuple(m) if isinstance(m, list) else tuple(m.split(' ', 1)))
        if pre is None:
            pre = 'qwen35'
            # prefer the regex shipped in tokenizer.json when it is one we know
            try:
                for p in tj['pre_tokenizer']['pretokenizers']:
                    pat = p.get('pattern', {}).get('Regex')
                    if pat:
                        for k, v in PRE_REGEX.items():
                            if pat == v:
                                pre = k
            except (KeyError, TypeError):
                pass
        if chat_template is None:
            chat_template = (tcfg or {}).get('chat_template')
        eos_tok = (tcfg or {}).get('eos_token')
        if eos_id is None and isinstance(eos_tok, str) and eos_tok in special:
            eos_id = special[eos_tok]
        if isinstance(eos_id, list):
            eos_id = eos_id[0]  # type: ignore[unreachable]  # FIXME
        return cls(
            tokens,
            merges,
            special,
            pre=pre,
            eos_id=eos_id,
            chat_template=chat_template,
            ignore_merges=bool(model.get('ignore_merges', False)),
            tokenizer_class=(tcfg or {}).get('tokenizer_class'),
        )

    @classmethod
    def from_tiktoken(
            cls,
            source: str | bytes | dict[bytes, int],
            tcfg: dict | None = None,
            eos_id: int | None = None,
            *,
            pre: str | None = None,
            chat_template: str | None = None,
    ) -> Tokenizer:
        """
        Build from a `tiktoken.model` file (lines of `<base64_bytes> <rank>`), raw file bytes, or a pre-parsed
        `dict[bytes, int]` rank map, plus `tokenizer_config.json` metadata (`added_tokens_decoder`, `pretokenize_regex`,
        `eos_token`, `tokenizer_class`, `chat_template`).
        """

        if isinstance(source, dict):
            tiktoken_ranks = dict(source)
        else:
            if isinstance(source, bytes):
                raw_lines = source.splitlines()
            else:
                with open(source, 'rb') as f:
                    raw_lines = f.read().splitlines()
            tiktoken_ranks = {}
            for line in raw_lines:
                if not line:
                    continue
                b64, rank_b = line.split()
                tiktoken_ranks[base64.b64decode(b64)] = int(rank_b)

        n = (max(tiktoken_ranks.values()) + 1) if tiktoken_ranks else 0
        b2u_tbl = _latin1_to_b2u_table()
        tokens = [''] * n
        for raw, rank in tiktoken_ranks.items():
            tokens[rank] = raw.decode('latin1').translate(b2u_tbl)

        cfg = tcfg or {}
        special: dict[str, int] = {}
        added = cfg.get('added_tokens_decoder')
        if isinstance(added, dict):
            for sid_str, info in sorted(added.items(), key=lambda kv: int(kv[0])):
                sid = int(sid_str)
                content = info['content'] if isinstance(info, dict) else str(info)
                if sid >= len(tokens):
                    tokens.extend([''] * (sid + 1 - len(tokens)))
                tokens[sid] = content
                special[content] = sid

        pre_pattern: str | None = None
        if pre is None:
            pat = cfg.get('pretokenize_regex')
            if isinstance(pat, str) and pat:
                matched = next((k for k, v in PRE_REGEX.items() if v == pat), None)
                if matched is not None:
                    pre = matched
                else:
                    pre = 'qwen35'
                    pre_pattern = pat
            else:
                pre = 'qwen35'

        if chat_template is None:
            chat_template = cfg.get('chat_template')
        eos_tok = cfg.get('eos_token')
        if isinstance(eos_tok, dict):
            eos_tok = eos_tok.get('content')
        if eos_id is None and isinstance(eos_tok, str) and eos_tok in special:
            eos_id = special[eos_tok]
        if isinstance(eos_id, list):
            eos_id = eos_id[0] if eos_id else None  # type: ignore[unreachable]

        bos_id: int | None = None
        bos_tok = cfg.get('bos_token')
        if isinstance(bos_tok, dict):
            bos_tok = bos_tok.get('content')
        if isinstance(bos_tok, str) and bos_tok in special:
            bos_id = special[bos_tok]

        return cls(
            tokens,
            [],
            special,
            pre=pre,
            eos_id=eos_id,
            bos_id=bos_id,
            add_bos=bool(cfg.get('add_bos_token', False)),
            chat_template=chat_template,
            ignore_merges=True,
            pre_pattern=pre_pattern,
            tiktoken_ranks=tiktoken_ranks,
            tokenizer_class=cfg.get('tokenizer_class'),
        )

    @classmethod
    def from_tekken(
            cls,
            source: str | dict[str, ta.Any],
            *,
            eos_id: int | None = None,
            chat_template: str | None = None,
    ) -> Tokenizer:
        """
        Build from a Mistral Tekken JSON file (`tekken.json`) or parsed dict: `default_num_special_tokens` special
        slots at ids `0..num_special-1` followed by byte-level Tiktoken BPE ranks shifted by `num_special`.
        """

        if isinstance(source, str):
            with open(source) as f:
                tk = json.load(f)
        else:
            tk = source

        cfg = tk['config']
        num_special = int(cfg.get('default_num_special_tokens', 1000))
        vocab_size = int(cfg.get('default_vocab_size', cfg.get('num_vocab_tokens', 0)))
        max_vocab = max(0, vocab_size - num_special) if vocab_size else len(tk['vocab'])

        b2u_tbl = _latin1_to_b2u_table()
        total = max(vocab_size, num_special + min(len(tk['vocab']), max_vocab))
        tokens = [''] * total
        special: dict[str, int] = {}

        for st in tk.get('special_tokens', ()):
            rank = int(st['rank'])
            if rank >= num_special:
                continue
            s = str(st['token_str'])
            if rank >= len(tokens):
                tokens.extend([''] * (rank + 1 - len(tokens)))
            tokens[rank] = s
            special[s] = rank

        tiktoken_ranks: dict[bytes, int] = {}
        for entry in tk['vocab']:
            rank = int(entry['rank'])
            if rank >= max_vocab:
                continue
            tid = num_special + rank
            raw = base64.b64decode(entry['token_bytes'])
            tiktoken_ranks[raw] = tid
            if tid >= len(tokens):
                tokens.extend([''] * (tid + 1 - len(tokens)))
            tokens[tid] = raw.decode('latin1').translate(b2u_tbl)

        pat = cfg.get('pattern')
        pre = 'qwen35'
        pre_pattern: str | None = None
        if isinstance(pat, str) and pat:
            matched = next((k for k, v in PRE_REGEX.items() if v == pat), None)
            if matched is not None:
                pre = matched
            else:
                pre_pattern = pat

        if eos_id is None:
            eos_id = special.get('</s>')
        bos_id = special.get('<s>')

        return cls(
            tokens,
            [],
            special,
            pre=pre,
            eos_id=eos_id,
            bos_id=bos_id,
            add_bos=False,
            chat_template=chat_template,
            ignore_merges=True,
            pre_pattern=pre_pattern,
            tiktoken_ranks=tiktoken_ranks,
            tokenizer_class=f"tekken:{cfg.get('version', '')}",
        )

    # BPE core

    def _bpe(self, word: str) -> tuple[str, ...]:
        cached = self._cache.get(word)
        if cached is not None:
            return cached
        syms = tuple(word)
        ranks = self.ranks
        while len(syms) > 1:
            best, best_rank = None, None
            for i in range(len(syms) - 1):
                r = ranks.get((syms[i], syms[i + 1]))
                if r is not None and (best_rank is None or r < best_rank):
                    best, best_rank = (syms[i], syms[i + 1]), r
            if best is None:
                break
            first, second = best
            out = []
            i = 0
            while i < len(syms):
                if i < len(syms) - 1 and syms[i] == first and syms[i + 1] == second:
                    out.append(first + second)
                    i += 2
                else:
                    out.append(syms[i])
                    i += 1
            syms = tuple(out)
        if len(self._cache) < 100_000:
            self._cache[word] = syms
        return syms

    def _bpe_tiktoken(self, piece: bytes) -> tuple[int, ...]:
        """Rank-based byte-level BPE over UTF-8 bytes: repeatedly merge the leftmost pair with minimum rank."""

        cached = self._tiktoken_cache.get(piece)
        if cached is not None:
            return cached
        ranks = check.not_none(self._tiktoken_ranks)
        n = len(piece)
        if n <= 1:
            return (ranks[piece],) if n == 1 and piece in ranks else ()

        out: tuple[int, ...]

        if n <= 64:
            parts = [piece[i:i + 1] for i in range(n)]
            while len(parts) > 1:
                best_i = -1
                best_rank = -1
                for i in range(len(parts) - 1):
                    r = ranks.get(parts[i] + parts[i + 1])
                    if r is not None and (best_rank < 0 or r < best_rank):
                        best_i = i
                        best_rank = r
                if best_i < 0:
                    break
                parts[best_i:best_i + 2] = [parts[best_i] + parts[best_i + 1]]
            out = tuple(ranks[p] for p in parts)
        else:
            starts = list(range(n))
            ends = list(range(1, n + 1))
            prev_i = list(range(-1, n - 1))
            next_i = [*range(1, n), -1]
            alive = [True] * n
            heap: list[tuple[int, int, int]] = []
            for i in range(n - 1):
                r = ranks.get(piece[i:i + 2])
                if r is not None:
                    heap.append((r, i, i + 1))
            heapq.heapify(heap)
            while heap:
                r, li, ri = heapq.heappop(heap)
                if not (alive[li] and alive[ri] and next_i[li] == ri):
                    continue
                if ranks.get(piece[starts[li]:ends[ri]]) != r:
                    continue
                ends[li] = ends[ri]
                alive[ri] = False
                nr = next_i[ri]
                next_i[li] = nr
                if nr >= 0:
                    prev_i[nr] = li
                    rr = ranks.get(piece[starts[li]:ends[nr]])
                    if rr is not None:
                        heapq.heappush(heap, (rr, li, nr))
                pl = prev_i[li]
                if pl >= 0:
                    lr = ranks.get(piece[starts[pl]:ends[li]])
                    if lr is not None:
                        heapq.heappush(heap, (lr, pl, li))
            out_list: list[int] = []
            cur = 0
            while cur >= 0:
                out_list.append(ranks[piece[starts[cur]:ends[cur]]])
                cur = next_i[cur]
            out = tuple(out_list)

        if len(self._tiktoken_cache) < 100_000:
            self._tiktoken_cache[piece] = out
        return out

    def _encode_plain(self, text: str) -> list[int]:
        ids: list[int] = []
        if self._tiktoken_ranks is not None:
            ranks = self._tiktoken_ranks
            for piece in self.pattern.findall(text):
                pb = piece.encode('utf-8')
                if (whole := ranks.get(pb)) is not None:
                    ids.append(whole)
                else:
                    ids.extend(self._bpe_tiktoken(pb))
            return ids
        vocab = self.vocab
        b2u = self.b2u
        for piece in self.pattern.findall(text):
            word = ''.join(b2u[b] for b in piece.encode('utf-8'))
            if self.ignore_merges and (whole := vocab.get(word)) is not None:
                ids.append(whole)
                continue
            for sym in self._bpe(word):
                i = vocab.get(sym)
                if i is None:  # should not happen with a complete byte vocab
                    ids.extend(vocab[c] for c in sym)
                else:
                    ids.append(i)
        return ids

    # public API

    def encode(
            self,
            text: str,
            add_bos: bool | None = None,
            parse_special: bool = True,
    ) -> list[int]:
        ids: list[int] = []
        if (self.add_bos if add_bos is None else add_bos) and self.bos_id is not None:
            ids.append(self.bos_id)
        if parse_special and self.special_re is not None:
            for chunk in self.special_re.split(text):
                if not chunk:
                    continue
                sid = self.special.get(chunk)
                if sid is not None:
                    ids.append(sid)
                else:
                    ids.extend(self._encode_plain(chunk))
        else:
            ids.extend(self._encode_plain(text))
        return ids

    def token_bytes(self, i: int) -> bytes:
        t = self.tokens[i]
        if i in self.special_ids:
            return t.encode('utf-8')
        try:
            return bytes(self.u2b[c] for c in t)
        except KeyError:  # not a byte-level string (e.g. odd added token)
            return t.encode('utf-8')

    def decode(
            self,
            ids: list[int],
            skip_special: bool = False,
    ) -> str:
        buf = b''.join(
            self.token_bytes(i)
            for i in ids
            if not (skip_special and i in self.special_ids)
        )
        return buf.decode('utf-8', errors='replace')

    class Streamer:
        """Incremental decoder that only emits complete UTF-8 sequences."""

        def __init__(self, tok: Tokenizer) -> None:
            super().__init__()

            self.tok, self.buf = tok, b''

        def push(self, i: int) -> str:
            self.buf += self.tok.token_bytes(i)
            try:
                s = self.buf.decode('utf-8')
                self.buf = b''
                return s
            except UnicodeDecodeError as e:
                s = (
                    self.buf[: e.start].decode('utf-8', errors='replace')
                    if e.start else
                    ''
                )
                self.buf = self.buf[e.start:]
                return s

        def flush(self) -> str:
            s, self.buf = self.buf.decode('utf-8', errors='replace'), b''
            return s
