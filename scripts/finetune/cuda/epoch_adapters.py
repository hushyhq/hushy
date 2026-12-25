"""`train.keep_epoch_adapters`: save the LoRA adapter at the end of every epoch to `<output_dir>/epoch-<n>`.

Why: the Trainer keeps only the last `save_total_limit` checkpoints plus the best by eval loss, so the end-of-epoch-1
weights are lost when a second epoch runs. Eval loss is a proxy; round 10 scores both the epoch-1 adapter and the
best one before choosing (2026-10-26).
"""

from __future__ import annotations

from pathlib import Path

try:  # the real base class on the training images; tests run without transformers
    from transformers import TrainerCallback as _Base
except ImportError:  # pragma: no cover - exercised only where transformers is missing
    _Base = object


class KeepEpochAdapters(_Base):
    def __init__(self, output_dir: str | Path) -> None:
        self.output_dir = Path(output_dir)
        self.saved: list[Path] = []

    def on_epoch_end(self, args, state, control, **kwargs):  # noqa: ANN001, ANN003
        model = kwargs.get("model")
        if model is None or not getattr(state, "is_world_process_zero", True):
            return control
        # The Trainer also calls on_epoch_end when it stops mid-epoch (early stopping): epoch 1.45 must not overwrite
        # the real epoch-1 adapter (2026-10-27: step 2700 overwrote epoch-1). Only whole epochs are saved.
        if state.epoch is None or abs(state.epoch - round(state.epoch)) > 1e-3:
            return control
        epoch = int(round(state.epoch))
        target = self.output_dir / f"epoch-{epoch}"
        model.save_pretrained(str(target))
        (target / "step.txt").write_text(f"{state.global_step}\n", encoding="utf-8")
        self.saved.append(target)
        print(f"[epochs] adapter after epoch {epoch} (step {state.global_step}) saved to {target}", flush=True)
        return control
