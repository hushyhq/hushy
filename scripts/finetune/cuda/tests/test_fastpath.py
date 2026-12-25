"""CPU tests for fastpath.py: the lean LoRA forward equals PEFT's, the FP8 frozen linear stays within FP8 error
of the float32 matmul (in its CPU emulation), quantises each row on its own (so packing cannot change a row), and the
flags wire into a PEFT model.

    cd scripts/finetune/cuda && python -m pytest tests -q
"""

from __future__ import annotations

import os
import sys
import types

import pytest
import torch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import fastpath  # noqa: E402
from test_packing import PAD, ROW_SHAPES, boundary_kernels, make_rows, tiny_lora_model  # noqa: E402,F401


def _grads(model):  # noqa: ANN001
    return {n: p.grad.clone() for n, p in model.named_parameters() if p.grad is not None}


def _loss(model, ids):  # noqa: ANN001
    return model(input_ids=ids).logits.float().pow(2).mean()


def test_lean_lora_forward_and_gradients_equal_peft(boundary_kernels):
    ids = torch.randint(1, 96, (2, 17), generator=torch.Generator().manual_seed(0))
    ref = tiny_lora_model()
    loss_ref = _loss(ref, ids)
    loss_ref.backward()
    lean = tiny_lora_model()
    assert fastpath.lean_lora(lean) == 13          # linear-attention layer 3 + MLP 3, attention layer 4 + MLP 3
    loss_lean = _loss(lean, ids)
    loss_lean.backward()
    assert torch.allclose(loss_lean, loss_ref, rtol=1e-5, atol=1e-6)
    ref_g, lean_g = _grads(ref), _grads(lean)
    assert ref_g.keys() == lean_g.keys() and ref_g
    for name in ref_g:
        assert torch.allclose(lean_g[name], ref_g[name], rtol=1e-4, atol=1e-6), name


def test_lean_lora_falls_back_when_adapters_are_disabled(boundary_kernels):
    ids = torch.randint(1, 96, (1, 9), generator=torch.Generator().manual_seed(1))
    model = tiny_lora_model()
    fastpath.lean_lora(model)
    with model.disable_adapter():
        off = model(input_ids=ids).logits
    on = model(input_ids=ids).logits
    assert not torch.allclose(off, on)              # the adapter matters, and disabling it still works


def test_disable_lora_input_cast_marks_every_lora_layer():
    model = tiny_lora_model()
    count = fastpath.disable_lora_input_cast(model)
    assert count == 13
    assert all(layer.cast_input_dtype_enabled is False for layer in fastpath.lora_layers(model))


def test_fp8_frozen_linear_matches_float32_within_fp8_error():
    torch.manual_seed(0)
    linear = torch.nn.Linear(64, 48, bias=False).requires_grad_(False)
    fp8 = fastpath.FP8FrozenLinear(linear)
    x = torch.randn(5, 7, 64, requires_grad=True)
    ref_x = x.detach().clone().requires_grad_(True)
    out, ref = fp8(x), linear(ref_x)
    assert out.shape == ref.shape == (5, 7, 48)
    assert (out - ref).norm() / ref.norm() < 0.06            # e4m3 has a 3-bit mantissa
    grad = torch.randn_like(ref)
    out.backward(grad)
    ref.backward(grad)
    assert (x.grad - ref_x.grad).norm() / ref_x.grad.norm() < 0.06
    assert fp8.source is None and fp8.cache is not None        # bf16 weight dropped once quantised


def test_fp8_rows_are_quantised_independently():
    """A row's output must not depend on the other rows in the matmul (packed vs alone)."""
    torch.manual_seed(1)
    fp8 = fastpath.FP8FrozenLinear(torch.nn.Linear(32, 16, bias=False).requires_grad_(False))
    rows = torch.randn(6, 32)
    rows[3] *= 100                                            # an outlier row must not change the others' scales
    q_together, s_together = fastpath._rowwise_eager(rows)
    for i in range(6):
        q_alone, s_alone = fastpath._rowwise_eager(rows[i:i + 1])
        assert torch.equal(q_together[i:i + 1].float(), q_alone.float()) and torch.equal(s_together[i:i + 1], s_alone)
    together = fp8(rows)
    alone = torch.cat([fp8(rows[i:i + 1]) for i in range(6)])
    assert torch.allclose(together, alone, rtol=1e-6, atol=1e-6)     # only float32 summation order may differ


def test_fp8_base_swaps_lora_base_layers_and_lora_still_trains(boundary_kernels):
    model = tiny_lora_model()
    assert fastpath.fp8_base(model) == 13
    assert all(isinstance(layer.base_layer, fastpath.FP8FrozenLinear) for layer in fastpath.lora_layers(model))
    fastpath.lean_lora(model)
    loss = _loss(model, torch.randint(1, 96, (1, 11), generator=torch.Generator().manual_seed(2)))
    loss.backward()
    grads = _grads(model)
    assert grads and all("lora_" in name for name in grads) and all(g.abs().sum() > 0 for g in grads.values())


def test_fp8_frozen_linear_refuses_a_trainable_or_biased_linear():
    with pytest.raises(ValueError):
        fastpath.FP8FrozenLinear(torch.nn.Linear(16, 16))       # trainable weight and bias


def test_hub_conv1d_passes_seq_idx_and_drops_other_kwargs(monkeypatch):
    from transformers.models.qwen3_5 import modeling_qwen3_5 as qwen

    calls = {}

    def fake_conv(x, weight, bias, seq_idx=None, activation=None):  # noqa: ANN001
        calls.update(seq_idx=seq_idx, activation=activation)
        return x

    fake = types.ModuleType("kernels")
    def fake_get_kernel(repo, revision=None, version=None):  # noqa: ANN001
        calls.update(repo=repo, revision=revision)
        return types.SimpleNamespace(causal_conv1d_fn=fake_conv, __name__=repo)

    fake.get_kernel = fake_get_kernel
    monkeypatch.setitem(sys.modules, "kernels", fake)
    monkeypatch.setattr(qwen, "causal_conv1d_fn", qwen.causal_conv1d_fn)
    fastpath.hub_conv1d()
    seq = torch.zeros(1, 4, dtype=torch.int32)
    qwen.causal_conv1d_fn(torch.zeros(1, 8, 4), torch.zeros(8, 4), None, activation="silu", seq_idx=seq,
                          cu_seq_lens_q=torch.tensor([0, 4]), max_length_q=4)
    assert calls["seq_idx"] is seq and calls["activation"] == "silu"
    assert calls["repo"] == fastpath.CONV1D_REPO and len(calls["revision"]) == 40     # pinned to a commit


def test_compile_regions_targets_decoder_mlps(monkeypatch):
    model = tiny_lora_model()
    compiled = []
    monkeypatch.setattr(torch.nn.Module, "compile", lambda self, **k: compiled.append(type(self).__name__))
    assert fastpath.compile_regions(model, "mlp") == 2
    assert fastpath.compile_regions(model, "layers") == 2
    with pytest.raises(SystemExit):
        fastpath.compile_regions(model, "attention")
