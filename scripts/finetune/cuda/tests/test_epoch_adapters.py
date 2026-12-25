import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from epoch_adapters import KeepEpochAdapters  # noqa: E402


class FakeModel:
    def save_pretrained(self, path: str) -> None:
        os.makedirs(path, exist_ok=True)
        with open(os.path.join(path, "adapter_model.safetensors"), "w") as handle:
            handle.write("x")


def test_saves_one_adapter_per_epoch_with_its_step(tmp_path):
    keep = KeepEpochAdapters(tmp_path)
    for epoch, step in ((1.0, 120), (2.0, 240)):
        keep.on_epoch_end(None, SimpleNamespace(epoch=epoch, global_step=step, is_world_process_zero=True), None, model=FakeModel())
    assert (tmp_path / "epoch-1" / "adapter_model.safetensors").exists()
    assert (tmp_path / "epoch-2" / "step.txt").read_text().strip() == "240"
    assert [p.name for p in keep.saved] == ["epoch-1", "epoch-2"]


def test_skips_without_a_model_or_off_the_main_process(tmp_path):
    keep = KeepEpochAdapters(tmp_path)
    keep.on_epoch_end(None, SimpleNamespace(epoch=1.0, global_step=10, is_world_process_zero=True), None)
    keep.on_epoch_end(None, SimpleNamespace(epoch=1.0, global_step=10, is_world_process_zero=False), None, model=FakeModel())
    assert keep.saved == [] and not (tmp_path / "epoch-1").exists()


def test_a_mid_epoch_stop_does_not_overwrite_the_last_whole_epoch(tmp_path):
    keep = KeepEpochAdapters(tmp_path)
    keep.on_epoch_end(None, SimpleNamespace(epoch=1.0, global_step=1859, is_world_process_zero=True), None, model=FakeModel())
    keep.on_epoch_end(None, SimpleNamespace(epoch=1.4524, global_step=2700, is_world_process_zero=True), None, model=FakeModel())
    assert (tmp_path / "epoch-1" / "step.txt").read_text().strip() == "1859"
    assert [p.name for p in keep.saved] == ["epoch-1"]
