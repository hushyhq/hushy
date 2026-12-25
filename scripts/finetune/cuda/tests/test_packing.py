"""CPU tests for padding-free packing (packing.py) and its answer-only loss.

    cd scripts/finetune/cuda && python -m pytest tests -q

The model tests build a two-layer Qwen3.5 (one Gated DeltaNet layer, one full-attention layer) in float32. On a
machine without flash-linear-attention and causal-conv1d, transformers runs reference kernels that ignore the
packing boundaries, so the tests swap in reference wrappers that honour them the way the real kernels do
(`cu_seqlens` for chunk_gated_delta_rule, `seq_idx` for causal_conv1d_fn). What is tested is our side of the
contract: that the collator's boundary kwargs reach those kernels through the model, PEFT and the trainer's loss,
and that the packed loss and its gradients equal the padded answer-only loss (`AnswerOnlyTrainer`)."""

from __future__ import annotations

import os
import sys
from types import SimpleNamespace

import pytest
import torch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from packing import IGNORE, chunked_answer_loss, collate_packed, pack_rows, packing_check, per_row_losses  # noqa: E402
from train_cuda import AnswerOnlyTrainer, PackedAnswerTrainer, collate  # noqa: E402

PAD = 0


def make_rows(lengths: list[tuple[int, int]], vocab: int = 96, seed: int = 0) -> list[dict[str, list[int]]]:
    """Rows of (prompt, answer) lengths with random token ids (never the pad id), labels -100 on the prompt."""
    gen = torch.Generator().manual_seed(seed)
    rows = []
    for prompt, answer in lengths:
        ids = torch.randint(1, vocab, (prompt + answer,), generator=gen).tolist()
        rows.append({"input_ids": ids, "labels": [IGNORE] * prompt + ids[prompt:]})
    return rows


# ------------------------------------------------------------------ pack_rows
def test_pack_rows_places_every_row_once_within_budget():
    lengths = [((i * 37) % 900) + 50 for i in range(500)]
    packs = pack_rows(lengths, 2048, seed=7)
    flat = sorted(i for pack in packs for i in pack)
    assert flat == list(range(500))
    assert all(sum(lengths[i] for i in pack) <= 2048 for pack in packs)
    assert sum(lengths) / (len(packs) * 2048) > 0.95


def test_pack_rows_is_deterministic_and_seeded():
    lengths = [((i * 53) % 700) + 10 for i in range(200)]
    assert pack_rows(lengths, 1024, seed=7) == pack_rows(lengths, 1024, seed=7)
    assert pack_rows(lengths, 1024, seed=7) != pack_rows(lengths, 1024, seed=8)


def test_pack_rows_refuses_a_row_longer_than_the_pack():
    with pytest.raises(ValueError, match="longer than pack_tokens"):
        pack_rows([10, 5000], 4096, seed=7)


# ------------------------------------------------------------------ collate_packed
def test_collate_packed_lays_out_boundaries_positions_and_tail():
    rows = make_rows([(5, 3), (4, 2), (6, 4)])
    batch = collate_packed(PAD, 32, with_stats=True)([rows])
    assert batch["input_ids"].shape == batch["labels"].shape == batch["position_ids"].shape == batch["seq_idx"].shape == (1, 32)
    assert batch["cu_seq_lens_q"].tolist() == [0, 8, 14, 24, 32]
    assert batch["cu_seq_lens_q"].dtype == batch["seq_idx"].dtype == torch.int32
    assert batch["position_ids"][0].tolist() == [*range(8), *range(6), *range(10), *range(8)]
    assert batch["seq_idx"][0].tolist() == [0] * 8 + [1] * 6 + [2] * 10 + [3] * 8
    assert batch["max_length_q"] == batch["max_length_k"] == 10
    assert batch["input_ids"][0, 24:].tolist() == [PAD] * 8
    assert batch["labels"][0, 24:].tolist() == [IGNORE] * 8
    assert batch["stat_real_tokens"] == 24


def test_answer_positions_cover_every_answer_token_and_never_cross_a_row():
    rows = make_rows([(5, 3), (4, 2), (6, 4)])
    batch = collate_packed(PAD, 32)([rows])
    labels, positions, targets = batch["labels"][0], batch["answer_positions"], batch["answer_targets"]
    assert positions.numel() == sum(sum(1 for x in r["labels"] if x != IGNORE) for r in rows) == 9
    assert torch.equal(targets, labels[positions + 1])
    seq = batch["seq_idx"][0]
    assert torch.equal(seq[positions], seq[positions + 1])       # the predicting position and its target share a row
    # the first token of every row is a prompt token, so no position predicts across a boundary
    starts = batch["cu_seq_lens_q"][:-1].long()
    assert (labels[starts] == IGNORE).all()


def test_collate_packed_refuses_a_row_that_starts_with_an_answer_token():
    row = {"input_ids": [5, 6, 7], "labels": [5, 6, 7]}
    with pytest.raises(ValueError, match="prompt token"):
        collate_packed(PAD, 8)([[row]])


def test_collate_packed_refuses_an_overfull_pack():
    with pytest.raises(ValueError, match="does not fit"):
        collate_packed(PAD, 8)([make_rows([(5, 5)])])


def test_collate_packed_full_pack_has_no_tail():
    batch = collate_packed(PAD, 16)([make_rows([(5, 3), (6, 2)])])
    assert batch["cu_seq_lens_q"].tolist() == [0, 8, 16]


# ------------------------------------------------------------------ chunked loss
@pytest.mark.parametrize("chunk", [1, 3, 7, 100])
def test_chunked_answer_loss_equals_plain_cross_entropy_with_gradients(chunk):
    gen = torch.Generator().manual_seed(1)
    logits = torch.randn(11, 50, generator=gen, dtype=torch.bfloat16).requires_grad_()
    targets = torch.randint(0, 50, (11,), generator=gen)
    ours = chunked_answer_loss(logits, targets, chunk)
    (grad_ours,) = torch.autograd.grad(ours, logits)
    ref = torch.nn.functional.cross_entropy(logits.float(), targets, reduction="sum")
    (grad_ref,) = torch.autograd.grad(ref, logits)
    assert torch.allclose(ours, ref, rtol=1e-6, atol=1e-5)
    assert torch.allclose(grad_ours.float(), grad_ref.float(), rtol=1e-2, atol=1e-3)


def test_chunked_answer_loss_of_nothing_is_zero_and_differentiable():
    logits = torch.randn(0, 10, requires_grad=True)
    loss = chunked_answer_loss(logits, torch.zeros(0, dtype=torch.long))
    loss.backward()
    assert float(loss.detach()) == 0.0


def test_per_row_losses_splits_by_row():
    logits = torch.zeros(4, 3)
    targets = torch.tensor([0, 1, 2, 0])
    positions = torch.tensor([1, 2, 9, 10])
    cu = torch.tensor([0, 8, 16], dtype=torch.int32)
    out = per_row_losses(logits, targets, positions, cu)
    assert len(out) == 2 and all(abs(x - torch.log(torch.tensor(3.0)).item()) < 1e-6 for x in out)


# ------------------------------------------------------------------ model-level: boundaries reach the kernels
@pytest.fixture()
def boundary_kernels(monkeypatch):
    """Reference Gated DeltaNet and causal conv that honour cu_seqlens / seq_idx, as the CUDA kernels do."""
    from transformers.models.qwen3_5 import modeling_qwen3_5 as m

    chunk, conv = m.torch_chunk_gated_delta_rule, m.causal_conv1d_fn
    seen = {"cu_seqlens": 0, "seq_idx": 0}

    def varlen_chunk(query, key, value, g, beta, initial_state=None, output_final_state=False,
                     use_qk_l2norm_in_kernel=False, cu_seqlens=None, **kwargs):
        if cu_seqlens is None:
            return chunk(query, key, value, g=g, beta=beta, initial_state=initial_state,
                         output_final_state=output_final_state, use_qk_l2norm_in_kernel=use_qk_l2norm_in_kernel)
        assert query.shape[0] == 1, "flash-linear-attention takes cu_seqlens with batch size 1 only"
        seen["cu_seqlens"] += 1
        bounds = cu_seqlens.tolist()
        parts = [chunk(query[:, a:b], key[:, a:b], value[:, a:b], g=g[:, a:b], beta=beta[:, a:b],
                       use_qk_l2norm_in_kernel=use_qk_l2norm_in_kernel)[0] for a, b in zip(bounds, bounds[1:])]
        return torch.cat(parts, dim=1), None

    def seq_conv(hidden_states, weight, bias=None, activation=None, seq_idx=None, **kwargs):
        if seq_idx is None:
            return conv(hidden_states, weight, bias, activation=activation)
        seen["seq_idx"] += 1
        ids = seq_idx[0]
        cuts = [0, *(torch.nonzero(ids[1:] != ids[:-1]).flatten() + 1).tolist(), ids.numel()]
        parts = [conv(hidden_states[:, :, a:b], weight, bias, activation=activation) for a, b in zip(cuts, cuts[1:])]
        return torch.cat(parts, dim=-1)

    monkeypatch.setattr(m, "torch_chunk_gated_delta_rule", varlen_chunk)
    monkeypatch.setattr(m, "causal_conv1d_fn", seq_conv)
    return seen


def tiny_lora_model(seed: int = 0):
    from peft import LoraConfig, get_peft_model
    from transformers import Qwen3_5TextConfig
    from transformers.models.qwen3_5.modeling_qwen3_5 import Qwen3_5ForCausalLM

    from train_cuda import DEFAULT_TARGETS

    torch.manual_seed(seed)
    config = Qwen3_5TextConfig(vocab_size=96, hidden_size=64, intermediate_size=96, num_hidden_layers=2,
                               layer_types=["linear_attention", "full_attention"], num_attention_heads=4, num_key_value_heads=2,
                               head_dim=16, linear_num_key_heads=2, linear_num_value_heads=4, linear_key_head_dim=16,
                               linear_value_head_dim=16, pad_token_id=PAD)
    model = Qwen3_5ForCausalLM(config).float()
    model.config.use_cache = False
    with torch.no_grad():                              # slow decay, so state carried across a boundary stays visible
        for layer in model.model.layers:
            if hasattr(layer, "linear_attn"):
                layer.linear_attn.A_log.fill_(-4.0)
                layer.linear_attn.dt_bias.fill_(-4.0)
    model = get_peft_model(model, LoraConfig(r=4, lora_alpha=8, lora_dropout=0.0, target_modules=DEFAULT_TARGETS,
                                             bias="none", task_type="CAUSAL_LM"))
    for name, param in model.named_parameters():      # LoRA B starts at zero; make the adapter matter for the gradient test
        if "lora_B" in name:
            torch.nn.init.normal_(param, std=0.05)
    return model


ROW_SHAPES = [(9, 4), (5, 6), (12, 3), (7, 7), (6, 2)]


def test_packing_check_passes_and_its_control_detects_a_leak(boundary_kernels):
    model = tiny_lora_model()
    result = packing_check(model, make_rows(ROW_SHAPES), PAD, width=64, n=5, seed=7, tolerance=1e-4)
    assert result["pass"], result
    assert result["sensitive"], result
    assert result["control_max_gap"] > 1e-3
    assert boundary_kernels["cu_seqlens"] > 0 and boundary_kernels["seq_idx"] > 0


def test_packed_loss_and_gradients_equal_the_padded_answer_only_loss(boundary_kernels):
    """AnswerOnlyTrainer on left-padded rows against PackedAnswerTrainer on the same rows packed: same loss,
    same LoRA gradients (float32), with the loss divided by the same answer-token count."""
    rows = make_rows(ROW_SHAPES, seed=3)
    answers = sum(sum(1 for x in r["labels"] if x != IGNORE) for r in rows)

    model = tiny_lora_model()
    model.train()
    padded = collate(PAD, answer_only=True)(rows)
    loss_padded = AnswerOnlyTrainer.compute_loss(None, model, dict(padded), num_items_in_batch=answers)
    loss_padded.backward()
    grads_padded = {n: p.grad.clone() for n, p in model.named_parameters() if p.grad is not None}
    model.zero_grad()

    packed = collate_packed(PAD, 64)([rows])
    loss_packed = PackedAnswerTrainer.compute_loss(SimpleNamespace(loss_chunk=5), model, dict(packed), num_items_in_batch=answers)
    loss_packed.backward()
    grads_packed = {n: p.grad.clone() for n, p in model.named_parameters() if p.grad is not None}

    assert torch.allclose(loss_packed, loss_padded, rtol=1e-5, atol=1e-6), (float(loss_packed), float(loss_padded))
    assert grads_padded.keys() == grads_packed.keys() and grads_packed
    for name in grads_padded:
        assert torch.allclose(grads_packed[name], grads_padded[name], rtol=1e-4, atol=1e-6), name


@pytest.mark.parametrize("dropped", [("seq_idx",), ("cu_seq_lens_q", "cu_seq_lens_k"), ("seq_idx", "cu_seq_lens_q", "cu_seq_lens_k")])
def test_without_boundaries_the_packed_loss_differs(boundary_kernels, dropped):
    """The same comparison with either boundary kwarg removed must fail, or the test above proves nothing."""
    rows = make_rows(ROW_SHAPES, seed=3)
    model = tiny_lora_model()
    model.eval()
    with torch.no_grad():
        padded = collate(PAD, answer_only=True)(rows)
        loss_padded = AnswerOnlyTrainer.compute_loss(None, model, dict(padded))
        packed = collate_packed(PAD, 64)([rows])
        for key in dropped:
            packed.pop(key)
        loss_leaky = PackedAnswerTrainer.compute_loss(SimpleNamespace(loss_chunk=5), model, dict(packed))
    assert abs(float(loss_leaky) - float(loss_padded)) > 1e-4


# ------------------------------------------------------------------ the whole trainer, end to end on the CPU
TOKENIZER_DIR = os.environ.get("HUSHY_TOKENIZER_DIR", "")


@pytest.mark.skipif(not TOKENIZER_DIR, reason="set HUSHY_TOKENIZER_DIR to a Qwen3.5 tokenizer folder (tokenizer.json, chat template)")
@pytest.mark.parametrize("packed", [False, True])
def test_train_cuda_runs_end_to_end_on_cpu(tmp_path, monkeypatch, boundary_kernels, packed):
    """`train_cuda.py --cpu-dry-run` on a tiny Qwen3.5 with the real tokenizer: the padded settings (packed=False)
    and the packed ones (packing, throughput log, stop_after_epochs) both train, evaluate and write their summary."""
    import json
    import shutil

    import yaml
    from transformers import AutoTokenizer, Qwen3_5TextConfig
    from transformers.models.qwen3_5.modeling_qwen3_5 import Qwen3_5ForCausalLM

    import train_cuda

    base = tmp_path / "base"
    tokenizer = AutoTokenizer.from_pretrained(TOKENIZER_DIR)
    tokenizer.save_pretrained(base)
    for extra in ("chat_template.jinja",):
        if os.path.exists(os.path.join(TOKENIZER_DIR, extra)):
            shutil.copy(os.path.join(TOKENIZER_DIR, extra), base / extra)
    config = Qwen3_5TextConfig(vocab_size=len(tokenizer), hidden_size=32, intermediate_size=64, num_hidden_layers=2,
                               layer_types=["linear_attention", "full_attention"], num_attention_heads=2, num_key_value_heads=1,
                               head_dim=16, linear_num_key_heads=1, linear_num_value_heads=2, linear_key_head_dim=16,
                               linear_value_head_dim=16, tie_word_embeddings=True)
    Qwen3_5ForCausalLM(config).save_pretrained(base)

    data = tmp_path / "data"
    data.mkdir()
    for name, count in (("train.jsonl", 48), ("valid.jsonl", 8)):
        with open(data / name, "w", encoding="utf-8") as handle:
            for i in range(count):
                words = " ".join(["um", "so", "the", "meeting", "is", "on", "friday"][: 3 + i % 5])
                messages = [{"role": "system", "content": "Clean up the transcript."},
                            {"role": "user", "content": f"Transcript: {words} {i}\nOutput:"},
                            {"role": "assistant", "content": json.dumps({"text": f"The meeting is on Friday {i}."})}]
                handle.write(json.dumps({"messages": messages}) + "\n")
    train = {"epochs": 2, "learning_rate": 1e-3, "batch_size": 4, "grad_accumulation_steps": 2, "max_seq_length": 256,
             "seed": 7, "eval_steps": 2, "gradient_checkpointing": False, "answer_only_logits": True, "dataloader_workers": 0,
             "pad_multiple": 64, "group_by_length": True}
    if packed:
        train.update({"packing": True, "pack_tokens": 512, "batch_size": 1, "log_throughput": True, "stop_after_epochs": 1.0})
    cfg = {"base_model": str(base), "data_dir": str(data), "output_dir": str(tmp_path / "run"), "quantization": "none",
           "lora": {"rank": 4, "alpha": 8, "dropout": 0.0}, "train": train}
    cfg_path = tmp_path / "cfg.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg))

    monkeypatch.setattr(sys, "argv", ["train_cuda.py", "--config", str(cfg_path), "--cpu-dry-run"])
    train_cuda.main()
    summary = json.loads((tmp_path / "run" / "train_summary.json").read_text())
    assert summary["train_rows"] == 48 and summary["final_eval_loss"] is not None
    steps = max(h.get("step", 0) for h in summary["log_history"])
    if packed:
        assert summary["packing"]["packs"] >= 2 and summary["packing"]["fill"] > 0.5
        assert summary["throughput"]["tok_s"] > 0
        assert steps == -(-summary["packing"]["packs"] // 2)  # one epoch of packs at accumulation 2, then the stop
    else:
        assert summary["packing"] is None and summary["throughput"] is None
        assert steps == 12                              # 48 rows / (4 x 2) per step x 2 epochs
    assert (tmp_path / "run" / "adapter" / "adapter_model.safetensors").exists()

