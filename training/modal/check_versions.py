"""Stop an image build when an installed package is not at its pinned version.

    python check_versions.py name==version ...

pip can move a package without an error. On 26 October 2026, installing liger-kernel took triton from 3.7.1 back to
3.6.0, which computes wrong gradients for Qwen3.5 on an H100. This check runs as the last build step, so version drift
ends a cheap CPU build and not a paid GPU run.
"""
import importlib.metadata
import sys


def drift(wanted: dict[str, str]) -> dict[str, tuple[str, str]]:
    """{package: (installed, wanted)} for every package that is not exactly at its pin."""
    found = {}
    for name, want in wanted.items():
        try:
            have = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            have = "missing"
        if have != want:
            found[name] = (have, want)
    return found


if __name__ == "__main__":
    pins = dict(arg.split("==", 1) for arg in sys.argv[1:])
    moved = drift(pins)
    if moved:
        sys.exit(f"version drift (installed, wanted): {moved}")
    print(f"all {len(pins)} pinned versions are exact")
