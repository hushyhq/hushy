"""Padding-free packing for train_cuda.py (`train.packing: true`).

Several tokenised chat rows are laid end to end in one row of a fixed width (`pack_tokens`), so a step carries no
padding and every step has the same shape (Triton kernels and autotuning never see a new width). The model must
still treat each row as its own sequence:

- full-attention layers: `position_ids` restart at 0 for every row, and `cu_seq_lens_q/k` + `max_length_q/k` give
  FlashAttention its variable-length boundaries (SDPA builds a block-diagonal mask from the position ids instead);
- Gated DeltaNet layers: `cu_seq_lens_q` reaches flash-linear-attention's `chunk_gated_delta_rule` (`cu_seqlens`,
  batch size 1), which resets the recurrent state at each boundary;
- the causal convolution in front of them: `seq_idx` (int32, one id per row) reaches causal-conv1d, which does not
  look across a change of id. Without it the first three positions of a row see the last three of the row before.

This is what transformers' `DataCollatorWithFlattening(return_flash_attn_kwargs=True, return_seq_idx=True)` returns,
plus a fixed width and the answer positions. The torch reference paths ignore all of these (they need
flash-linear-attention and causal-conv1d); `train_cuda.py --packing-check N` compares packed against one-row-at-a-time
losses on the real kernels before any packed run is trusted.

Loss: unchanged. Labels are -100 on every prompt token, so the first token of each row is never a target and no
position predicts across a boundary. `answer_positions` are the positions p whose next label is an answer token
(the logits that are needed), `answer_targets` those labels; the loss is their summed cross-entropy divided by the
number of answer tokens in the optimiser step, as in `AnswerOnlyTrainer`.
"""

from __future__ import annotations

import random
from typing import Any

import torch
from torch.utils.checkpoint import checkpoint

IGNORE = -100


def pack_rows(lengths: list[int], budget: int, seed: int, open_bins: int = 8) -> list[list[int]]:
    """Group row indices into packs of at most `budget` tokens.

    Rows are taken in a seeded random order (so each pack mixes tasks, like a shuffled batch) and placed first-fit
    into up to `open_bins` open packs; when all are open and none has room, the fullest is closed. On one 19,978-row
    mix this filled 99.3% of 16,384-token packs (a plain greedy fill, `open_bins=1`, fills 95%)."""
    too_long = [i for i, n in enumerate(lengths) if n > budget]
    if too_long:
        raise ValueError(f"{len(too_long)} rows are longer than pack_tokens={budget} (first: row {too_long[0]})")
    order = list(range(len(lengths)))
    random.Random(seed).shuffle(order)
    used: list[int] = []
    packs: list[list[int]] = []
    open_: list[int] = []
    for i in order:
        n = lengths[i]
        target = next((b for b in open_ if used[b] + n <= budget), None)
        if target is None:
            if len(open_) == max(1, open_bins):
                open_.remove(max(open_, key=lambda b: used[b]))
            packs.append([])
            used.append(0)
            target = len(packs) - 1
            open_.append(target)
        packs[target].append(i)
        used[target] += n
    return packs


class PackedRows(torch.utils.data.Dataset):
    """A list of packs; each item is the list of rows (`{"input_ids", "labels"}`) in that pack."""

    def __init__(self, items: list[dict[str, list[int]]], budget: int, seed: int, open_bins: int = 8) -> None:
        self.budget = budget
        lengths = [len(row["input_ids"]) for row in items]
        self.packs = [[items[i] for i in pack] for pack in pack_rows(lengths, budget, seed, open_bins)]
        self.real_tokens = sum(lengths)

    def __len__(self) -> int:
        return len(self.packs)

    def __getitem__(self, index: int) -> list[dict[str, list[int]]]:
        return self.packs[index]

    def fill(self) -> float:
        return self.real_tokens / max(1, len(self.packs) * self.budget)


def collate_packed(pad_id: int, width: int, with_stats: bool = False):
    """Collate one pack (a list of rows; the DataLoader batch size is 1) into a `[1, width]` row.

    The tail after the last row is padding, laid out as one more sequence (its own position ids, seq id and
    boundary) with labels -100, so it never mixes into a real row and the width never changes."""

    def _collate(batch: list[list[dict[str, list[int]]]]) -> dict[str, Any]:
        rows = [row for pack in batch for row in pack]
        ids: list[int] = []
        labels: list[int] = []
        positions: list[int] = []
        seq: list[int] = []
        bounds = [0]
        for k, row in enumerate(rows):
            n = len(row["input_ids"])
            if row["labels"][0] != IGNORE:
                raise ValueError("a packed row must start with a prompt token (label -100)")
            ids += row["input_ids"]
            labels += row["labels"]
            positions += range(n)
            seq += [k] * n
            bounds.append(bounds[-1] + n)
        real = len(ids)
        if real > width:
            raise ValueError(f"pack of {real} tokens does not fit width {width}")
        lengths = [b - a for a, b in zip(bounds, bounds[1:])]
        if real < width:
            tail = width - real
            ids += [pad_id] * tail
            labels += [IGNORE] * tail
            positions += range(tail)
            seq += [len(rows)] * tail
            bounds.append(width)
            lengths.append(tail)
        label_t = torch.tensor(labels, dtype=torch.long)
        answer = torch.nonzero(label_t[1:] != IGNORE).flatten()
        cu = torch.tensor(bounds, dtype=torch.int32)
        out: dict[str, Any] = {
            "input_ids": torch.tensor(ids, dtype=torch.long)[None],
            "labels": label_t[None],
            "position_ids": torch.tensor(positions, dtype=torch.long)[None],
            "seq_idx": torch.tensor(seq, dtype=torch.int32)[None],
            "cu_seq_lens_q": cu,
            "cu_seq_lens_k": cu,
            "max_length_q": max(lengths),
            "max_length_k": max(lengths),
            "answer_positions": answer,
            "answer_targets": label_t[1:][answer],
        }
        if with_stats:
            out["stat_real_tokens"] = real
        return out

    return _collate


def chunked_answer_loss(logits: torch.Tensor, targets: torch.Tensor, chunk: int = 2048) -> torch.Tensor:
    """Summed cross-entropy of `logits` [n, vocab] (any dtype) against `targets` [n], computed in float32 one chunk
    at a time. Each chunk is checkpointed, so only one chunk's float32 copy (chunk x vocab x 4 bytes, 2 GB at 2,048
    rows and a 248k vocabulary) exists at once, in the forward and in the backward."""
    if logits.shape[0] == 0:
        return logits.sum() * 0.0

    def _part(x: torch.Tensor, y: torch.Tensor) -> torch.Tensor:
        return torch.nn.functional.cross_entropy(x.float(), y, ignore_index=IGNORE, reduction="sum")

    total = logits.new_zeros((), dtype=torch.float32)
    for start in range(0, logits.shape[0], chunk):
        x, y = logits[start:start + chunk], targets[start:start + chunk]
        total = total + (checkpoint(_part, x, y, use_reentrant=False) if torch.is_grad_enabled() else _part(x, y))
    return total


MODEL_KEYS = ("input_ids", "position_ids", "seq_idx", "cu_seq_lens_q", "cu_seq_lens_k", "max_length_q", "max_length_k")


def per_row_losses(logits: torch.Tensor, targets: torch.Tensor, positions: torch.Tensor, cu: torch.Tensor) -> list[float]:
    """Mean answer loss of each packed row (used by the packing check): row k owns positions in [cu[k], cu[k+1])."""
    token = torch.nn.functional.cross_entropy(logits.float(), targets, reduction="none")
    row = torch.bucketize(positions, cu[1:].to(positions.device).long(), right=True)
    out = []
    for k in range(len(cu) - 1):
        mine = token[row == k]
        if mine.numel():
            out.append(float(mine.mean()))
    return out


def _to(batch: dict[str, Any], device: torch.device, keys: tuple[str, ...]) -> dict[str, Any]:
    return {k: (v.to(device) if torch.is_tensor(v) else v) for k, v in batch.items() if k in keys}


def packing_check(model, items: list[dict[str, list[int]]], pad_id: int, width: int, n: int, seed: int,  # noqa: ANN001
                  tolerance: float = 0.02) -> dict[str, Any]:
    """Answer loss of `n` rows computed three ways, in eval mode: each row alone (the reference), packed with the
    boundary kwargs (what training uses), and packed with position ids only (a negative control: what a collator
    without `cu_seq_lens_q` / `seq_idx` gives; the linear-attention state then flows across rows). Passes when every
    packed row is within `tolerance` nats of its reference, the mean gap is under a quarter of that, and the control is
    visibly worse (`sensitive`: otherwise the check could not have seen a leak, so it does not pass)."""
    rows = random.Random(seed).sample(items, min(n, len(items)))
    collate = collate_packed(pad_id, width)
    device = next(model.parameters()).device
    was_training = model.training
    model.eval()
    packed: list[float] = []
    leaky: list[float] = []
    alone: list[float] = []
    try:
        with torch.no_grad():
            for pack in pack_rows([len(r["input_ids"]) for r in rows], width, seed):
                batch = collate([[rows[i] for i in pack]])
                positions, targets = batch["answer_positions"].to(device), batch["answer_targets"].to(device)
                logits = model(**_to(batch, device, MODEL_KEYS), logits_to_keep=positions).logits[0]
                packed += per_row_losses(logits, targets, positions, batch["cu_seq_lens_q"])
                logits = model(**_to(batch, device, ("input_ids", "position_ids")), logits_to_keep=positions).logits[0]
                leaky += per_row_losses(logits, targets, positions, batch["cu_seq_lens_q"])
                for i in pack:
                    labels = torch.tensor(rows[i]["labels"], device=device)
                    where = torch.nonzero(labels[1:] != IGNORE).flatten()
                    ids = torch.tensor(rows[i]["input_ids"], device=device)[None]
                    logits = model(input_ids=ids, logits_to_keep=where).logits[0]
                    alone.append(float(torch.nn.functional.cross_entropy(logits.float(), labels[1:][where])))
    finally:
        model.train(was_training)
    gaps = [abs(a - b) for a, b in zip(packed, alone)]
    leaks = [abs(a - b) for a, b in zip(leaky, alone)]
    mean_gap, mean_leak = sum(gaps) / len(gaps), sum(leaks) / len(leaks)
    return {
        "rows": len(alone), "mean_loss_alone": round(sum(alone) / len(alone), 4),
        "max_gap": round(max(gaps), 5), "mean_gap": round(mean_gap, 5),
        "control_max_gap": round(max(leaks), 5), "control_mean_gap": round(mean_leak, 5),
        "sensitive": mean_leak > 2 * mean_gap,
        "pass": max(gaps) <= tolerance and mean_gap <= tolerance / 4 and mean_leak > 2 * mean_gap,
    }
