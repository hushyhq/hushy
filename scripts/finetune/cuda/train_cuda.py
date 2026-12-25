#!/usr/bin/env python3
"""LoRA / QLoRA fine-tune of a Qwen cleanup model on a Linux CUDA box (Hugging Face PEFT).

    python train_cuda.py --config configs/qwen3.5-2b.yaml

Same data files as the Mac path (`train.jsonl` / `valid.jsonl` from
`murmur-eval finetune export`: chat rows of compact system prompt, "Transcript: …\\nOutput:"
user turn, and the exact `{"text":"…"}` answer), rendered with the model's own chat template in
non-thinking mode, loss on the answer tokens only. Trains on the original bf16 Hugging Face
weights; `merge.py` folds the adapter back in, and the Mac converts the merged model to 4-bit
MLX (`../convert_mlx.sh`) for evaluation through the Swift runtime.

The voice-actions data (`scripts/finetune/tools`, `configs/*-tools.yaml`) uses the same format:
tools-v1 system prompt, "Now: …\nUtterance: …" user turn, the exact tool envelope as the
answer, mixed with a replayed cleanup slice. Its rows are ~4× longer, so those presets set
`answer_only_logits: true` (`AnswerOnlyTrainer`: logits for the answer positions only) and
usually start from the cleanup fine-tune's merged checkpoint instead of the Hugging Face base.

Qwen3.5 checkpoints are multimodal (`Qwen3_5ForConditionalGeneration`); they are loaded with
their own class and trained text-only, and LoRA only touches the language model's layers, so the
merged checkpoint has exactly the original structure (what `mlx_lm.convert` expects).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import time
from pathlib import Path
from typing import Any

import torch
import yaml
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from torch.utils.data import Dataset, SequentialSampler
import fastpath
from packing import MODEL_KEYS, PackedRows, chunked_answer_loss, collate_packed, packing_check
from transformers import (
    AutoConfig,
    AutoModelForCausalLM,
    AutoTokenizer,
    EarlyStoppingCallback,
    Trainer,
    TrainerCallback,
    TrainingArguments,
)

# Language-model projections only (attention, Gated DeltaNet linear attention, MLP); the vision
# tower's modules (`blocks.N.attn.qkv`, `…proj`, `linear_fc*`) never match.
DEFAULT_TARGETS = (
    r".*layers\.\d+\.(self_attn\.(q_proj|k_proj|v_proj|o_proj)"
    r"|linear_attn\.(in_proj_qkv|in_proj_z|out_proj)"
    r"|mlp\.(gate_proj|up_proj|down_proj))$"
)


def load_config(path: str) -> dict[str, Any]:
    with open(path, encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    for key in ("base_model", "data_dir", "output_dir"):
        if not config.get(key):
            raise SystemExit(f"config: '{key}' is required")
    for key in ("data_dir", "output_dir"):
        if "heldout" in str(config[key]).lower() or "voicelab" in str(config[key]).lower():
            raise SystemExit(f"config: refusing {key}={config[key]!r} (held-out / Voice Lab paths are never used)")
    return config


def model_class(base: str):
    config = AutoConfig.from_pretrained(base, trust_remote_code=False)
    if getattr(config, "vision_config", None) is not None:
        from transformers import AutoModelForImageTextToText

        return AutoModelForImageTextToText
    return AutoModelForCausalLM


class ChatRows(Dataset):
    """Tokenised chat rows: labels are -100 on the prompt, the answer is trained."""

    def __init__(self, path: Path, tokenizer, max_len: int) -> None:  # noqa: ANN001
        self.items: list[dict[str, list[int]]] = []
        skipped = 0
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                messages = json.loads(line)["messages"]
                full = tokenizer.apply_chat_template(messages, tokenize=False, enable_thinking=False)
                prompt = tokenizer.apply_chat_template(
                    messages[:-1], tokenize=False, add_generation_prompt=True, enable_thinking=False
                )
                if not full.startswith(prompt):
                    raise ValueError("chat template: prompt is not a prefix of the conversation")
                prompt_ids = tokenizer(prompt, add_special_tokens=False)["input_ids"]
                answer_ids = tokenizer(full[len(prompt) :], add_special_tokens=False)["input_ids"]
                ids = prompt_ids + answer_ids
                if len(ids) > max_len:
                    skipped += 1
                    continue
                self.items.append({"input_ids": ids, "labels": [-100] * len(prompt_ids) + answer_ids})
        print(f"{path.name}: {len(self.items)} rows ({skipped} over {max_len} tokens skipped)")

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, index: int) -> dict[str, list[int]]:
        return self.items[index]


def collate(pad_id: int, answer_only: bool = False, pad_multiple: int = 0):
    """Pads a batch. With `answer_only`, pads on the left (every answer ends the row) and adds
    `keep`: how many trailing positions need logits (longest answer + 1). With `pad_multiple`, the
    width is rounded up to that multiple: Triton kernels (flash-linear-attention) compile once per
    shape, and a new width every step recompiled them (H100, 2026-10-25: steps swung from 0.8 s to 4 s)."""

    def _collate(batch: list[dict[str, list[int]]]) -> dict[str, torch.Tensor]:
        width = max(len(row["input_ids"]) for row in batch)
        if pad_multiple:
            width = -(-width // pad_multiple) * pad_multiple
        ids = torch.full((len(batch), width), pad_id, dtype=torch.long)
        labels = torch.full((len(batch), width), -100, dtype=torch.long)
        mask = torch.zeros((len(batch), width), dtype=torch.long)
        for i, row in enumerate(batch):
            n = len(row["input_ids"])
            span = slice(width - n, width) if answer_only else slice(0, n)
            ids[i, span] = torch.tensor(row["input_ids"])
            labels[i, span] = torch.tensor(row["labels"])
            mask[i, span] = 1
        out = {"input_ids": ids, "labels": labels, "attention_mask": mask}
        if answer_only:
            answer = max(sum(1 for label in row["labels"] if label != -100) for row in batch)
            out["keep"] = torch.tensor(min(width, answer + 1))
        return out

    return _collate


def length_grouped(items: list, batch: int, seed: int, pool: int = 64) -> list:
    """Order rows so each batch holds rows of similar length (less padding), with batches in random order.
    Transformers 5 removed `group_by_length`; the trainer reads this order sequentially. Shuffle, sort each pool of
    `batch * pool` rows by length, cut into batches, shuffle the batches."""
    rng = random.Random(seed)
    order = list(range(len(items)))
    rng.shuffle(order)
    batches = []
    step = batch * pool
    for start in range(0, len(order), step):
        chunk = sorted(order[start:start + step], key=lambda i: len(items[i]["input_ids"]), reverse=True)
        batches += [chunk[i:i + batch] for i in range(0, len(chunk), batch)]
    rng.shuffle(batches)
    return [items[i] for b in batches for i in b]


def sequential(cls: type) -> type:
    """`cls` reading the training set in its stored order (set by `length_grouped`) instead of shuffling it."""
    return type(f"Sequential{cls.__name__}", (cls,), {"_get_train_sampler": lambda self, *a, **k: SequentialSampler(self.train_dataset)})


class AnswerOnlyTrainer(Trainer):
    """Computes logits only for the answer positions (`logits_to_keep`), not the whole prompt.

    The tools rows carry a ~1,350-token system prompt and a ~100-token answer; with a 248k
    vocabulary the full-sequence logits (batch × seq × vocab, upcast to fp32 for the loss) are the
    largest memory term and a large share of the compute, yet only the answer is trained. Rows are
    left-padded, so the last `keep` positions cover every answer: position p predicts token p+1,
    so logits[:, :-1] line up with labels[:, -(keep-1):]. Same loss as the default, summed over
    answer tokens and divided by the batch's token count (so gradient accumulation stays exact).
    """

    def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):  # noqa: ANN001
        labels = inputs.pop("labels")
        keep = int(inputs.pop("keep"))
        outputs = model(**inputs, logits_to_keep=keep)
        logits = outputs.logits[:, :-1, :].float()
        targets = labels[:, -(keep - 1):].to(logits.device)
        loss = torch.nn.functional.cross_entropy(
            logits.reshape(-1, logits.size(-1)), targets.reshape(-1), ignore_index=-100, reduction="sum")
        count = num_items_in_batch if num_items_in_batch is not None else (targets != -100).sum()
        loss = loss / count
        return (loss, outputs) if return_outputs else loss


class PackedAnswerTrainer(Trainer):
    """`train.packing`: one packed row per micro-batch (packing.py). Logits only at the positions that predict an
    answer token (`logits_to_keep` as an index tensor), cross-entropy in float32 chunks; summed and divided by the
    step's answer-token count, exactly as `AnswerOnlyTrainer`."""

    loss_chunk = 2048

    def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):  # noqa: ANN001
        inputs.pop("labels")
        positions, targets = inputs.pop("answer_positions"), inputs.pop("answer_targets")
        outputs = model(**{k: v for k, v in inputs.items() if k in MODEL_KEYS}, logits_to_keep=positions)
        loss = chunked_answer_loss(outputs.logits[0], targets.to(outputs.logits.device), self.loss_chunk)
        count = num_items_in_batch if num_items_in_batch is not None else max(1, targets.numel())
        loss = loss / count
        return (loss, outputs) if return_outputs else loss


class TokenCounter:
    """Real (non-padding), padded and answer tokens seen in training micro-batches. Values may be GPU tensors
    (padded batches) and are only turned into numbers when a log line is written."""

    def __init__(self) -> None:
        self.real, self.padded, self.answer = 0, 0, 0

    def add(self, inputs: dict) -> None:
        if "stat_real_tokens" in inputs:                       # packed: counted by the collator on the CPU
            self.real += inputs.pop("stat_real_tokens")
            self.padded += inputs["input_ids"].numel()
            self.answer += inputs["answer_targets"].numel()
        elif "attention_mask" in inputs:                       # padded batches
            self.real += inputs["attention_mask"].sum()
            self.padded += inputs["input_ids"].numel()
            self.answer += (inputs["labels"] != -100).sum()
        else:                                                  # padding-free batches of another trainer (TRL, Unsloth)
            self.real += inputs["input_ids"].numel()
            self.padded += inputs["input_ids"].numel()
            self.answer += (inputs["labels"][..., 1:] != -100).sum()

    def snapshot(self) -> tuple[int, int, int]:
        return int(self.real), int(self.padded), int(self.answer)


def counting(cls: type, counter: TokenCounter) -> type:
    """`cls` that counts the tokens of every training micro-batch before computing its loss (`train.log_throughput`)."""

    def compute_loss(self, model, inputs, *a, **k):  # noqa: ANN001, ANN002, ANN003
        if model.training:
            counter.add(inputs)
        else:
            inputs.pop("stat_real_tokens", None)
        return cls.compute_loss(self, model, inputs, *a, **k)

    return type(f"Counting{cls.__name__}", (cls,), {"compute_loss": compute_loss})


class Throughput(TrainerCallback):
    """Tokens per second of training steps only: the wall time between consecutive step ends, leaving out a step
    whose interval holds an evaluation or a checkpoint save, and the first step (kernel compilation). Adds
    `tok_s` (real tokens), `tok_s_padded`, `answer_tok_s`, `s_per_step` and `tflops_4n` (4 x language-model
    parameters x tokens: the forward and input-gradient matmuls of a frozen base; recompute is not counted) to each
    training entry of `log_history` (so train_summary.json has them), and appends them to $HUSHY_THROUGHPUT_LOG when set."""

    def __init__(self, counter: TokenCounter, params: int) -> None:
        self.counter, self.flops_per_token, self.path = counter, 4 * params, os.environ.get("HUSHY_THROUGHPUT_LOG")
        self.prev_time, self.prev_tokens, self.skip = None, (0, 0, 0), True
        self.window = [0.0, 0, 0, 0, 0]                 # seconds, steps, real, padded, answer
        self.total = [0.0, 0, 0, 0, 0]

    def on_step_end(self, args, state, control, **kwargs):  # noqa: ANN001, ANN003
        if torch.cuda.is_available():
            torch.cuda.synchronize()
        now, tokens = time.perf_counter(), self.counter.snapshot()
        if self.prev_time is not None and not self.skip:
            delta = [now - self.prev_time, 1, *(a - b for a, b in zip(tokens, self.prev_tokens))]
            self.window = [a + b for a, b in zip(self.window, delta)]
            self.total = [a + b for a, b in zip(self.total, delta)]
        self.prev_time, self.prev_tokens, self.skip = now, tokens, False

    def on_evaluate(self, args, state, control, **kwargs):  # noqa: ANN001, ANN003
        self.skip = True

    def on_save(self, args, state, control, **kwargs):  # noqa: ANN001, ANN003
        self.skip = True

    def rates(self, window: list) -> dict:
        seconds, steps, real, padded, answer = window
        return {"tok_s": round(real / seconds), "tok_s_padded": round(padded / seconds), "answer_tok_s": round(answer / seconds),
                "s_per_step": round(seconds / steps, 3), "tflops_4n": round(self.flops_per_token * real / seconds / 1e12, 1)}

    def on_log(self, args, state, control, logs=None, **kwargs):  # noqa: ANN001, ANN003
        if logs is None or "loss" not in logs or self.window[1] == 0:
            return
        logs.update(self.rates(self.window))
        if state.log_history and state.log_history[-1].get("step") == state.global_step:
            state.log_history[-1].update(self.rates(self.window))   # Trainer.log copied `logs` before calling callbacks
        if self.path:
            with open(self.path, "a", encoding="utf-8") as handle:
                handle.write(json.dumps({"step": state.global_step, "loss": logs.get("loss"), **self.rates(self.window),
                                         "peak_mem_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2) if torch.cuda.is_available() else None}) + "\n")
        self.window = [0.0, 0, 0, 0, 0]

    def summary(self) -> dict:
        return self.rates(self.total) if self.total[1] else {}


class StopAfter(TrainerCallback):
    """`train.stop_after_steps` (or `stop_after_epochs`): end training at this step, with an evaluation and a save there,
    keeping the learning-rate schedule of the full `epochs`. Reproduces a run that was early-stopped at that point."""

    def __init__(self, step: int) -> None:
        self.step = step

    def on_step_end(self, args, state, control, **kwargs):  # noqa: ANN001, ANN003
        if state.global_step >= self.step:
            control.should_training_stop = True
            control.should_evaluate = True
            control.should_save = True


def language_model_params(model) -> int:  # noqa: ANN001
    """Parameters of the decoder layers (no embeddings, output head or vision tower): the per-token matmul work."""
    return sum(p.numel() for name, p in model.named_parameters() if ".layers." in name and "visual" not in name and "lora_" not in name)


def apply_liger(model) -> None:  # noqa: ANN001
    """`train.liger`: Liger's fused RMSNorm (zero-centred, as Qwen3.5) and SwiGLU, patched into the loaded model before
    LoRA wraps its projections. No Liger loss: the answer-only loss above already computes only the needed logits."""
    if getattr(model.config, "model_type", "") not in {"qwen3_5", "qwen3_5_text"}:
        raise SystemExit(f"config: liger is wired for Qwen3.5 only, not {model.config.model_type}")
    from liger_kernel.transformers import apply_liger_kernel_to_qwen3_5

    apply_liger_kernel_to_qwen3_5(rope=False, cross_entropy=False, fused_linear_cross_entropy=False, rms_norm=True, swiglu=True, model=model)


class PeakMemory(TrainerCallback):
    def on_log(self, args, state, control, logs=None, **kwargs):  # noqa: ANN001, ANN003
        if torch.cuda.is_available() and logs is not None:
            logs["peak_mem_gb"] = round(torch.cuda.max_memory_allocated() / 2**30, 2)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--fresh", action="store_true", help="ignore existing checkpoints and start over")
    parser.add_argument("--cpu-dry-run", action="store_true",
                        help="fp32 on CPU, no workers — only to check the code path on a machine without CUDA")
    parser.add_argument("--packing-check", type=int, default=0, metavar="N",
                        help="compare packed against one-row-at-a-time answer losses on N training rows, print the result and exit "
                             "(exit 3 when they disagree); needs train.packing")
    args = parser.parse_args()
    config = load_config(args.config)
    dtype = torch.float32 if args.cpu_dry_run else torch.bfloat16
    train_cfg, lora_cfg = config.get("train", {}), config.get("lora", {})
    seed = int(train_cfg.get("seed", 7))
    random.seed(seed)
    torch.manual_seed(seed)

    out = Path(config["output_dir"])
    out.mkdir(parents=True, exist_ok=True)
    tokenizer = AutoTokenizer.from_pretrained(config["base_model"])
    pad_id = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else tokenizer.eos_token_id

    quant = str(config.get("quantization", "none")).lower()
    load_kwargs: dict[str, Any] = {"dtype": dtype}
    if quant in {"4bit", "nf4", "qlora"}:
        from transformers import BitsAndBytesConfig

        load_kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.bfloat16,
        )
    if config.get("attn_implementation"):
        load_kwargs["attn_implementation"] = config["attn_implementation"]
    cls = model_class(config["base_model"])
    model = cls.from_pretrained(config["base_model"], **load_kwargs)
    model.config.use_cache = False
    if "quantization_config" in load_kwargs and config.get("kbit_fp32_cast", True):
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    elif "quantization_config" in load_kwargs:
        # Gemma 4's edge models carry very large embedding tables that stay unquantised; casting them
        # to float32 (what prepare_model_for_kbit_training does) does not fit a 12 GB card. Freeze the
        # base as loaded, keep its dtype, and turn on checkpointing by hand.
        for param in model.parameters():
            param.requires_grad = False
        model.gradient_checkpointing_enable()
        model.enable_input_require_grads()
    if torch.cuda.is_available():
        print(f"loaded: {torch.cuda.memory_allocated() / 2**30:.2f} GiB allocated on the card", flush=True)
    if train_cfg.get("liger"):
        apply_liger(model)
    if train_cfg.get("conv1d_kernel") == "hub":
        fastpath.timed("causal conv1d from the Hub", fastpath.hub_conv1d)
    params = language_model_params(model)

    rank = int(lora_cfg.get("rank", 32))
    model = get_peft_model(model, LoraConfig(
        r=rank, lora_alpha=int(lora_cfg.get("alpha", 2 * rank)), lora_dropout=float(lora_cfg.get("dropout", 0.05)),
        target_modules=lora_cfg.get("target_modules", DEFAULT_TARGETS), bias="none", task_type="CAUSAL_LM",
    ))
    model.print_trainable_parameters()
    if train_cfg.get("fp8_base"):
        fastpath.timed("FP8 frozen base projections", fastpath.fp8_base, model)
    if train_cfg.get("lora_lean"):
        fastpath.timed("lean LoRA forward", fastpath.lean_lora, model)

    data = Path(config["data_dir"])
    max_len = int(train_cfg.get("max_seq_length", 768))
    train_rows = ChatRows(data / "train.jsonl", tokenizer, max_len)
    valid_rows = ChatRows(data / "valid.jsonl", tokenizer, max_len)
    if train_cfg.get("max_train_rows"):  # smoke preset: a small, fixed slice
        train_rows.items = train_rows.items[: int(train_cfg["max_train_rows"])]
        valid_rows.items = valid_rows.items[: max(16, int(train_cfg["max_train_rows"]) // 10)]
    if train_cfg.get("max_valid_rows"):  # long rows: evaluate on a fixed slice (the file is shuffled)
        valid_rows.items = valid_rows.items[: int(train_cfg["max_valid_rows"])]
    answer_only = bool(train_cfg.get("answer_only_logits", False))
    packing = bool(train_cfg.get("packing", False))

    batch = int(train_cfg.get("batch_size", 8))
    accumulation = int(train_cfg.get("grad_accumulation_steps", 2))
    if packing:
        # Packed: one row of `pack_tokens` per micro-batch; answer-only logits always (packing.py).
        width = int(train_cfg.get("pack_tokens", 16384))
        if width < max_len:
            raise SystemExit(f"config: pack_tokens ({width}) must be at least max_seq_length ({max_len})")
        if batch != 1:
            raise SystemExit("config: with packing, batch_size is 1 (one packed row per micro-batch); set pack_tokens instead")
        if args.packing_check:
            # The Trainer is what moves the model to the GPU, and it is never built for a check; the
            # linear-attention and causal-conv1d kernels only run on CUDA tensors.
            if torch.cuda.is_available():
                model.to("cuda")
            result = packing_check(model, train_rows.items, pad_id, width, args.packing_check, seed)
            print(json.dumps({"packing_check": result}), flush=True)
            raise SystemExit(0 if result["pass"] else 3)
        if str(config.get("attn_implementation", "sdpa")) == "sdpa":
            print("[packing] full-attention layers on SDPA: correct (block-diagonal mask) but every pack pays width^2 attention; "
                  "set attn_implementation to a FlashAttention kernel", flush=True)
        open_bins = int(train_cfg.get("pack_open_bins", 8))
        train_set: Dataset = PackedRows(train_rows.items, width, seed, open_bins)
        valid_set: Dataset = PackedRows(valid_rows.items, width, seed, open_bins)
        print(f"[packing] {len(train_rows.items)} rows -> {len(train_set)} packs of {width} tokens ({train_set.fill():.1%} filled); "
              f"valid {len(valid_rows.items)} rows -> {len(valid_set)} packs", flush=True)
        log_tokens = bool(train_cfg.get("log_throughput", False))
        data_collator = collate_packed(pad_id, width, with_stats=log_tokens)
    elif args.packing_check:
        raise SystemExit("--packing-check needs train.packing: true")
    else:
        train_set, valid_set = train_rows, valid_rows
        data_collator = collate(pad_id, answer_only, int(train_cfg.get("pad_multiple", 0)))
    epochs = float(train_cfg.get("epochs", 2))
    steps_per_epoch = math.ceil(len(train_set) / (batch * accumulation))
    eval_steps = int(train_cfg.get("eval_steps", max(20, steps_per_epoch // 4)))
    checkpointing_kwargs: dict[str, Any] = {"use_reentrant": False}
    if int(train_cfg.get("checkpoint_every_n_layers", 1)) > 1:  # selective: only every n-th decoder layer is recomputed
        checkpointing_kwargs["every_n_layers"] = int(train_cfg["checkpoint_every_n_layers"])
    training_args = TrainingArguments(
        output_dir=str(out / "checkpoints"), per_device_train_batch_size=batch, per_device_eval_batch_size=batch,
        gradient_accumulation_steps=accumulation, num_train_epochs=epochs, max_steps=int(train_cfg.get("max_steps", -1)),
        learning_rate=float(train_cfg.get("learning_rate", 1e-4)), lr_scheduler_type="cosine",
        warmup_steps=max(1, int(0.05 * (int(train_cfg.get("max_steps", 0)) or steps_per_epoch * epochs))),
        weight_decay=0.0, bf16=not args.cpu_dry_run, use_cpu=args.cpu_dry_run, logging_steps=10, eval_strategy="steps", eval_steps=eval_steps,
        save_strategy="steps", save_steps=eval_steps, save_total_limit=2, load_best_model_at_end=True,
        metric_for_best_model="eval_loss", greater_is_better=False,
        gradient_checkpointing=bool(train_cfg.get("gradient_checkpointing", True)),
        gradient_checkpointing_kwargs=checkpointing_kwargs, report_to="none", seed=seed,
        dataloader_num_workers=0 if args.cpu_dry_run else int(train_cfg.get("dataloader_workers", 2)), remove_unused_columns=False,
        prediction_loss_only=answer_only or packing, torch_compile=bool(train_cfg.get("torch_compile", False)),
    )
    trainer_cls = PackedAnswerTrainer if packing else AnswerOnlyTrainer if answer_only else Trainer
    if packing:
        PackedAnswerTrainer.loss_chunk = int(train_cfg.get("loss_chunk_tokens", 2048))
    elif train_cfg.get("group_by_length"):
        train_set.items = length_grouped(train_set.items, batch * accumulation, seed)
        trainer_cls = sequential(trainer_cls)
    callbacks: list[TrainerCallback] = [EarlyStoppingCallback(early_stopping_patience=int(train_cfg.get("patience", 3))), PeakMemory()]
    throughput = None
    if train_cfg.get("log_throughput"):
        counter = TokenCounter()
        trainer_cls = counting(trainer_cls, counter)
        throughput = Throughput(counter, params)
        callbacks.append(throughput)
    if train_cfg.get("keep_epoch_adapters"):  # keep each epoch's adapter beyond save_total_limit, to score them all
        from epoch_adapters import KeepEpochAdapters

        callbacks.append(KeepEpochAdapters(out))
    if train_cfg.get("stop_after_steps") or train_cfg.get("stop_after_epochs"):
        stop = int(train_cfg.get("stop_after_steps") or math.ceil(float(train_cfg["stop_after_epochs"]) * steps_per_epoch))
        print(f"[schedule] {epochs:g}-epoch schedule ({math.ceil(steps_per_epoch * epochs)} steps), stopping at step {stop}", flush=True)
        callbacks.append(StopAfter(stop))
    if train_cfg.get("lora_input_cast", True) is False:   # after the packing check: it needs the Trainer's autocast
        fastpath.timed("LoRA input cast off", fastpath.disable_lora_input_cast, model)
    if train_cfg.get("compile_regions"):
        fastpath.timed(f"compile {train_cfg['compile_regions']}", fastpath.compile_regions, model, str(train_cfg["compile_regions"]))
    trainer = trainer_cls(
        model=model, args=training_args, train_dataset=train_set, eval_dataset=valid_set,
        data_collator=data_collator, callbacks=callbacks,
    )
    started = time.time()
    # Resume after an interruption (the box sleeping mid-run): the newest checkpoint under
    # <output_dir>/checkpoints carries model, optimizer, scheduler and data-order state.
    checkpoints = sorted((out / "checkpoints").glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[-1]))
    resume = str(checkpoints[-1]) if checkpoints and not args.fresh else None
    if resume:
        print(f"resuming from {resume}")
    trainer.train(resume_from_checkpoint=resume)
    minutes = (time.time() - started) / 60
    metrics = trainer.evaluate()
    trainer.model.save_pretrained(str(out / "adapter"))
    tokenizer.save_pretrained(str(out / "adapter"))
    summary = {
        "base_model": config["base_model"], "quantization": quant, "rank": rank, "answer_only_logits": answer_only,
        "train_rows": len(train_rows.items),
        "valid_rows": len(valid_rows.items), "minutes": round(minutes, 1), "final_eval_loss": metrics.get("eval_loss"),
        "packing": {"pack_tokens": width, "packs": len(train_set), "fill": round(train_set.fill(), 4)} if packing else None,
        "throughput": throughput.summary() if throughput else None,
        "peak_mem_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2) if torch.cuda.is_available() else None,
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "log_history": trainer.state.log_history,
    }
    with open(out / "train_summary.json", "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    print(json.dumps({k: v for k, v in summary.items() if k != "log_history"}, indent=2))


if __name__ == "__main__":
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    main()
