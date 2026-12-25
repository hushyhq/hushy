"""Opt-in speed paths for train_cuda.py. Each one is a flag under `train:`; none is on by default.

- `lora_input_cast: false`  PEFT keeps LoRA weights in float32 and casts every LoRA input to float32 before the A
  projection (`_cast_input_dtype`), 7 times per layer; under the Trainer's bf16 autocast the matmul casts it straight back.
  Turning PEFT's cast off keeps the input in bf16. Same values (bf16 -> fp32 -> bf16 is exact), fewer copies.
- `lora_lean: true`  a lean forward for the plain LoRA Linear (one adapter, no dropout, no variant): the low-rank update
  is added to the frozen output in one `addmm` with the scaling folded into B, instead of a cast, two matmuls, a multiply
  and an add. Falls back to PEFT's own forward for anything else.
- `fp8_base: true`  the frozen base projections run their two matmuls (forward, input gradient) in FP8 with row-wise
  scales (`torch._scaled_mm`), weights quantised once. torchao's float8 training is not used: its Float8Linear always
  computes the weight gradient, which a frozen base never needs (torchao 0.18 float8_linear.py, backward).
- `conv1d_kernel: hub`  the causal convolution from the Hub's prebuilt kernels-community/causal-conv1d (sm_70 to sm_120)
  instead of the image's sm_90-only build: what lets an A100 or L40S run the same stack.
- `compile_regions: mlp | layers`  torch.compile per decoder MLP (or per decoder layer) instead of the whole model, so a
  graph break inside flash-linear-attention stays local.
"""

from __future__ import annotations

import time
from types import MethodType

import torch
import torch.nn.functional as F


# ------------------------------------------------------------------ LoRA
def lora_layers(model):  # noqa: ANN001, ANN201
    from peft.tuners.lora.layer import Linear as LoraLinear

    return [m for m in model.modules() if isinstance(m, LoraLinear)]


def disable_lora_input_cast(model) -> int:  # noqa: ANN001
    """`lora_input_cast: false`. Valid under autocast (the Trainer's bf16 run): the A matmul then sees bf16 x and casts
    its float32 weight. Returns the number of LoRA layers changed."""
    layers = lora_layers(model)
    for layer in layers:
        layer.cast_input_dtype_enabled = False
    return len(layers)


def _lean_forward(self, x: torch.Tensor, *args, **kwargs) -> torch.Tensor:  # noqa: ANN001, ANN002, ANN003
    """base(x) + (x A^T) (s B)^T as one addmm. The A and B weights are cast to x's dtype (bf16 on the card, a cheap
    32-row copy), so no activation is ever cast."""
    if self.disable_adapters or self.merged or args or kwargs or len(self.active_adapters) != 1:
        return self._peft_forward(x, *args, **kwargs)
    name = self.active_adapters[0]
    if name not in self.lora_A or name in self.lora_variant or not isinstance(self.lora_dropout[name], torch.nn.Identity):
        return self._peft_forward(x, *args, **kwargs)
    result = self.base_layer(x)
    a = self.lora_A[name].weight.to(x.dtype)
    b = (self.lora_B[name].weight * self.scaling[name]).to(x.dtype)
    low = F.linear(x, a)
    out = torch.addmm(result.reshape(-1, result.shape[-1]), low.reshape(-1, low.shape[-1]), b.t())
    return out.view(result.shape)


def lean_lora(model) -> int:  # noqa: ANN001
    """`lora_lean: true`: give every LoRA Linear the lean forward (PEFT's stays reachable as `_peft_forward`)."""
    layers = lora_layers(model)
    for layer in layers:
        layer._peft_forward = layer.forward
        layer.forward = MethodType(_lean_forward, layer)
    return len(layers)


# ------------------------------------------------------------------ FP8 frozen base
E4M3 = torch.float8_e4m3fn
E4M3_MAX = 448.0                     # e4m3 for activations, weights and gradients, as torchao's row-wise recipe


def _rowwise_eager(t: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """Quantise each row of a 2-D tensor to e4m3 with its own float32 scale (row amax / 448)."""
    scale = t.abs().amax(dim=1, keepdim=True).float().clamp(min=1e-12) / E4M3_MAX
    return (t.float() / scale).to(E4M3), scale


_rowwise_compiled = None


def _allow_recompiles(limit: int = 64) -> None:
    """One compiled graph per input shape (FP8: 3 input widths and 5 output widths; regions: one per module kind);
    Dynamo's default limit of 8 would silently fall back to eager after that."""
    for key in ("recompile_limit", "cache_size_limit"):
        if hasattr(torch._dynamo.config, key):
            setattr(torch._dynamo.config, key, max(getattr(torch._dynamo.config, key), limit))


def _rowwise(t: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """On the card the quantisation is compiled into one read of t and one FP8 write (eager it is four passes,
    which would eat most of what the FP8 matmul saves)."""
    global _rowwise_compiled
    if not t.is_cuda:
        return _rowwise_eager(t)
    if _rowwise_compiled is None:
        _allow_recompiles()
        _rowwise_compiled = torch.compile(_rowwise_eager, dynamic=False)
    return _rowwise_compiled(t)


def _mm(a8: torch.Tensor, sa: torch.Tensor, b8_t: torch.Tensor, sb: torch.Tensor, out_dtype: torch.dtype) -> torch.Tensor:
    """a8 [M,K] (row-wise scales sa [M,1]) times b8_t [K,N] (column scales sb [1,N]). `torch._scaled_mm` on a card that
    has FP8 tensor cores, otherwise the same arithmetic in float32 (CPU tests)."""
    if a8.is_cuda:
        return torch._scaled_mm(a8, b8_t, scale_a=sa, scale_b=sb, out_dtype=out_dtype)
    return ((a8.float() * sa) @ (b8_t.float() * sb)).to(out_dtype)


class _FP8FrozenMatmul(torch.autograd.Function):
    @staticmethod
    def forward(ctx, x2: torch.Tensor, w8: torch.Tensor, sw: torch.Tensor, wt8: torch.Tensor, swt: torch.Tensor):  # noqa: ANN001
        x8, sx = _rowwise(x2)
        ctx.save_for_backward(wt8, swt)
        ctx.out_dtype = x2.dtype
        return _mm(x8, sx, w8.t(), sw.view(1, -1), x2.dtype)

    @staticmethod
    def backward(ctx, grad: torch.Tensor):  # noqa: ANN001
        wt8, swt = ctx.saved_tensors
        g8, sg = _rowwise(grad.contiguous())
        return _mm(g8, sg, wt8.t(), swt.view(1, -1), ctx.out_dtype), None, None, None, None


class FP8FrozenLinear(torch.nn.Module):
    """A frozen nn.Linear (no bias) whose forward and input-gradient matmuls run in FP8. The weight is quantised on first
    use, on the device it is used on, twice: per output row (forward: x W^T) and per input column (backward: g W); the
    bf16 weight is then dropped. Activations are quantised per row (per token), so a packed row and the same row alone
    get the same scales. Saves nothing for backward but the FP8 weight."""

    def __init__(self, linear: torch.nn.Linear) -> None:
        super().__init__()
        if linear.bias is not None or linear.weight.requires_grad:
            raise ValueError("FP8FrozenLinear takes a frozen Linear without bias")
        self.in_features, self.out_features = linear.in_features, linear.out_features
        self.source = linear.weight            # bf16, kept until the first forward quantises it
        self.cache: tuple[torch.Tensor, ...] | None = None

    def _quantise(self, device: torch.device) -> None:
        w = self.source.detach().to(device)
        w8, sw = _rowwise_eager(w)                          # [N,K], [N,1]
        wt8, swt = _rowwise_eager(w.t().contiguous())       # [K,N], [K,1]
        self.cache = (w8, sw.flatten(), wt8, swt.flatten())
        self.source = None

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if self.cache is None or self.cache[0].device != x.device:
            self._quantise(x.device)
        out = _FP8FrozenMatmul.apply(x.reshape(-1, self.in_features), *self.cache)
        return out.view(*x.shape[:-1], self.out_features)


def fp8_base(model) -> int:  # noqa: ANN001
    """`fp8_base: true`: swap the frozen base Linear inside every LoRA layer (the 7 projections per decoder layer) for an
    FP8FrozenLinear. Run after get_peft_model, so LoRA itself stays as built (float32 weights, bf16 compute)."""
    layers = [m for m in lora_layers(model) if isinstance(m.base_layer, torch.nn.Linear)
              and m.base_layer.in_features % 16 == 0 and m.base_layer.out_features % 16 == 0]
    for layer in layers:
        layer.base_layer = FP8FrozenLinear(layer.base_layer)
    return len(layers)


# ------------------------------------------------------------------ causal conv from the Hub
# kernels 0.16 refuses an unpinned Hub kernel ("a kernel version or revision must be specified"). Pinned
# to the commit of the repo's v1 branch (resolved 2026-10-26), so every run loads the same build.
CONV1D_REPO = "kernels-community/causal-conv1d"
CONV1D_REVISION = "19d5632c27565e020a0aa0169bc7ad44a2c7080b"
def hub_conv1d() -> str:
    """`conv1d_kernel: hub`: route Qwen3.5's causal_conv1d_fn to kernels-community/causal-conv1d (same API, `seq_idx`
    included), built for sm_70 to sm_120. The image's own causal-conv1d is built for sm_90 only."""
    from kernels import get_kernel
    from transformers.models.qwen3_5 import modeling_qwen3_5 as qwen

    hub = get_kernel(CONV1D_REPO, revision=CONV1D_REVISION)

    def causal_conv1d_fn(hidden_states, weight, bias=None, activation=None, seq_idx=None, **_):  # noqa: ANN001, ANN003
        return hub.causal_conv1d_fn(hidden_states, weight, bias, seq_idx=seq_idx, activation=activation)

    qwen.causal_conv1d_fn = causal_conv1d_fn
    return getattr(hub, "__name__", "kernels-community/causal-conv1d")


# ------------------------------------------------------------------ regional compile
def compile_regions(model, regions: str) -> int:  # noqa: ANN001
    """`compile_regions: mlp` compiles each decoder MLP, `layers` each whole decoder layer, in place (nn.Module.compile).
    Modules of the same class share one compiled graph (torch inlines built-in modules), so this compiles once per kind."""
    from transformers.modeling_layers import GradientCheckpointingLayer

    _allow_recompiles()
    count = 0
    for name, module in model.named_modules():
        if "visual" in name:
            continue
        if regions == "layers" and isinstance(module, GradientCheckpointingLayer):
            module.compile(dynamic=False)
            count += 1
        elif regions == "mlp" and name.endswith(".mlp"):
            module.compile(dynamic=False)
            count += 1
    if not count:
        raise SystemExit(f"config: compile_regions={regions!r} matched no module (use mlp or layers)")
    return count


def timed(label: str, fn, *a, **k):  # noqa: ANN001, ANN002, ANN003, ANN201
    started = time.perf_counter()
    out = fn(*a, **k)
    print(f"[fastpath] {label}: {out} ({time.perf_counter() - started:.1f} s)", flush=True)
    return out
