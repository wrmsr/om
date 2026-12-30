# ruff: noqa: N803 N806
"""
Mistral 5 multi-stream wide residual (`num_residuals = 3`, `max_forget = 0.1`):

The residual stream between layers is a single tensor `R` of shape `[B, T, num_residuals * hidden]` so multi-device
`transfer(r)`, `tail(r, n)`, `torch.compile`, and CUDA graphs all operate on one contiguous array:

  enter:  R = [x, x, ..., x]                                  (replicated across `num_residuals` streams)
  read:   h = rms_norm(sum_s sigmoid(read_logit)[s] * R_s, pre_norm, eps)
  write:  R'_s = (1 - max_forget * sigmoid(retention_logit)[s]) * R_s + sigmoid(write_logit)[s] * y
  exit:   x = rms_norm(sum_s sigmoid(readout_logit)[s] * R_s, final_norm, eps)

`WideShortcutBlock` composes a mixer (`GatedDeltaProduct` or `DsaAttention`) with a paired `ShortcutLatentMoE` whose
routed path reads `R_pre` (before the mixer writes) through `shortcut_moe_reader` + `shortcut_moe_pre_norm`, while
its shared expert reads `R_post` (after the mixer writes) through `ffn_connection.reader` + `ffn_norm`, and writes
`y_shared + y_routed` back through `ffn_connection.writer`.
"""
import typing as ta

from ....core.mixing import Connection
from ....core.mixing import Layer
from ....core.mixing import Mixer
from ....core.mixing import ResidualStream
from ....core.mixing import StateLayout
from ....core.mixing import StepContext
from ....ops.base import Array
from ....ops.base import Ops
from .moe import ShortcutLatentMoE


##


def _wide_mix(ops: Ops, r: Array, weights: Array, num_residuals: int, hidden: int) -> Array:
    """Weighted sum across the `num_residuals` streams of `r [B, T, S * H]` -> `[B, T, H]` in `r.dtype`."""

    B, T, _ = r.shape
    streams = ops.reshape(ops.f32(r), (B, T, num_residuals, hidden))
    mixed = ops.sum(streams * weights[None, None, :, None], 2)
    return ops.cast(mixed, r.dtype)


class WideResidualStream(ResidualStream):
    """Multi-stream wide residual entry (replicated embedding) and exit (weighted sum + final RMSNorm)."""

    def __init__(
            self,
            *,
            ops: Ops,
            num_residuals: int,
            hidden: int,
            readout_logit: Array,
            norm: Array,
            eps: float,
    ) -> None:
        super().__init__()

        self._num_residuals = num_residuals
        self._hidden = hidden
        self._readout_w = ops.sigmoid(ops.f32(readout_logit))  # [S] f32
        self._norm = norm
        self._eps = eps

    def enter(self, ops: Ops, x: Array) -> Array:
        return ops.concat([x] * self._num_residuals, -1)

    def exit(self, ops: Ops, r: Array) -> Array:
        mixed = _wide_mix(ops, r, self._readout_w, self._num_residuals, self._hidden)
        return ops.rms_norm(mixed, self._norm, self._eps)


class WideResidualReader:
    """Read-only view into the wide residual stream (used by `shortcut_moe_reader` + `shortcut_moe_pre_norm`)."""

    def __init__(
            self,
            *,
            ops: Ops,
            num_residuals: int,
            hidden: int,
            read_logit: Array,
            pre_norm: Array,
            eps: float,
    ) -> None:
        super().__init__()

        self._num_residuals = num_residuals
        self._hidden = hidden
        self._read_w = ops.sigmoid(ops.f32(read_logit))  # [S] f32
        self._pre_norm = pre_norm
        self._eps = eps

    def read_only(self, ops: Ops, r: Array) -> Array:
        mixed = _wide_mix(ops, r, self._read_w, self._num_residuals, self._hidden)
        return ops.rms_norm(mixed, self._pre_norm, self._eps)


class WideResidualConnection(Connection):
    """One sublayer's read (weighted stream sum + pre-RMSNorm) and discounted write into the wide residual."""

    def __init__(
            self,
            *,
            ops: Ops,
            num_residuals: int,
            hidden: int,
            read_logit: Array,
            write_logit: Array,
            retention_logit: Array,
            pre_norm: Array,
            eps: float,
            max_forget: float,
    ) -> None:
        super().__init__()

        self._num_residuals = num_residuals
        self._hidden = hidden
        self._read_w = ops.sigmoid(ops.f32(read_logit))  # [S] f32
        self._write_w = ops.sigmoid(ops.f32(write_logit))  # [S] f32
        self._retention = 1.0 - max_forget * ops.sigmoid(ops.f32(retention_logit))  # [S] f32
        self._pre_norm = pre_norm
        self._eps = eps

    def read(self, ops: Ops, r: Array) -> tuple[Array, ta.Any]:
        mixed = _wide_mix(ops, r, self._read_w, self._num_residuals, self._hidden)
        return ops.rms_norm(mixed, self._pre_norm, self._eps), None

    def write(self, ops: Ops, r: Array, y: Array, carry: ta.Any) -> Array:
        B, T, _ = r.shape
        S = self._num_residuals
        H = self._hidden
        streams = ops.reshape(ops.f32(r), (B, T, S, H))
        updated = streams * self._retention[None, None, :, None] + ops.f32(y)[:, :, None, :] * self._write_w[None, None, :, None]  # noqa: E501
        return ops.cast(ops.reshape(updated, (B, T, S * H)), r.dtype)


class WideShortcutBlock(Layer):
    """
    A Mistral 5 mixer paired with a Shortcut Latent MoE:

      1. `y_m, st = mixer(mixer_conn.read(R_pre))`
      2. `R_post = mixer_conn.write(R_pre, y_m)`
      3. `x_rt = shortcut_reader.read_only(R_pre)`
      4. `x_sh = ffn_conn.read(R_post)`
      5. `y_e = moe.forward_pair(x_sh, x_rt)`
      6. `R_out = ffn_conn.write(R_post, y_e)`
    """

    def __init__(
            self,
            *,
            index: int,
            mixer: Mixer,
            mixer_conn: WideResidualConnection,
            shortcut_reader: WideResidualReader,
            ffn_conn: WideResidualConnection,
            moe: ShortcutLatentMoE,
    ) -> None:
        super().__init__()

        self.index = index
        self.mixer = mixer
        self.mixer_conn = mixer_conn
        self.shortcut_reader = shortcut_reader
        self.ffn_conn = ffn_conn
        self.moe = moe

    @property
    def state(self) -> StateLayout:
        return self.mixer.state

    def __call__(
            self,
            ops: Ops,
            r: Array,
            pos: int,
            state: ta.Any,
            ids: ta.Any = None,
    ) -> tuple[Array, ta.Any]:
        r_pre = r
        h_m, carry_m = self.mixer_conn.read(ops, r_pre)
        y_m, state = self.mixer(ops, h_m, pos, state)
        ops.tap(f'layers.{self.index}.mixer', y_m)
        r_post = self.mixer_conn.write(ops, r_pre, y_m, carry_m)

        x_rt = self.shortcut_reader.read_only(ops, r_pre)
        x_sh, carry_f = self.ffn_conn.read(ops, r_post)
        y_e = self.moe.forward_pair(ops, x_sh, x_rt)
        r_out = self.ffn_conn.write(ops, r_post, y_e, carry_f)
        ops.tap(f'layers.{self.index}.out', r_out)

        ops.materialize(r_out, *state)
        return r_out, state

    def step(self, ops: Ops, r: Array, ctx: StepContext, state: ta.Any) -> tuple[Array, ta.Any]:
        r_pre = r
        h_m, carry_m = self.mixer_conn.read(ops, r_pre)
        y_m, state = self.mixer.step(ops, h_m, ctx, state)
        r_post = self.mixer_conn.write(ops, r_pre, y_m, carry_m)

        x_rt = self.shortcut_reader.read_only(ops, r_pre)
        x_sh, carry_f = self.ffn_conn.read(ops, r_post)
        y_e = self.moe.forward_pair(ops, x_sh, x_rt)
        r_out = self.ffn_conn.write(ops, r_post, y_e, carry_f)

        ops.materialize(r_out, *state)
        return r_out, state


class ShortcutBlock(Layer):
    """
    Single-stream residual block with a Shortcut Latent MoE (used by Mistral 5's built-in MTP draft layer):

      1. `r_post = r_pre + mixer(rms_norm(r_pre, mixer_norm))`
      2. `x_sh = rms_norm(r_post, ffn_norm)`
      3. `x_rt = rms_norm(r_pre, shortcut_norm)` (or `x_sh` if `shortcut_norm is None`)
      4. `r_out = r_post + moe.forward_pair(x_sh, x_rt)`
    """

    def __init__(
            self,
            *,
            index: int,
            mixer: Mixer,
            mixer_norm: Array,
            ffn_norm: Array,
            shortcut_norm: Array | None,
            moe: ShortcutLatentMoE,
            eps: float,
    ) -> None:
        super().__init__()

        self.index = index
        self.mixer = mixer
        self.mixer_norm = mixer_norm
        self.ffn_norm = ffn_norm
        self.shortcut_norm = shortcut_norm
        self.moe = moe
        self.eps = eps

    @property
    def state(self) -> StateLayout:
        return self.mixer.state

    def __call__(
            self,
            ops: Ops,
            r: Array,
            pos: int,
            state: ta.Any,
            ids: ta.Any = None,
    ) -> tuple[Array, ta.Any]:
        r_pre = r
        h_m = ops.rms_norm(r_pre, self.mixer_norm, self.eps)
        y_m, state = self.mixer(ops, h_m, pos, state)
        r_post = r_pre + y_m

        x_sh = ops.rms_norm(r_post, self.ffn_norm, self.eps)
        x_rt = ops.rms_norm(r_pre, self.shortcut_norm, self.eps) if self.shortcut_norm is not None else x_sh
        r_out = r_post + self.moe.forward_pair(ops, x_sh, x_rt)

        ops.materialize(r_out, *state)
        return r_out, state

    def step(self, ops: Ops, r: Array, ctx: StepContext, state: ta.Any) -> tuple[Array, ta.Any]:
        r_pre = r
        h_m = ops.rms_norm(r_pre, self.mixer_norm, self.eps)
        y_m, state = self.mixer.step(ops, h_m, ctx, state)
        r_post = r_pre + y_m

        x_sh = ops.rms_norm(r_post, self.ffn_norm, self.eps)
        x_rt = ops.rms_norm(r_pre, self.shortcut_norm, self.eps) if self.shortcut_norm is not None else x_sh
        r_out = r_post + self.moe.forward_pair(ops, x_sh, x_rt)

        ops.materialize(r_out, *state)
        return r_out, state
