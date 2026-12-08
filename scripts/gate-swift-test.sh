#!/usr/bin/env bash
# Runs the full Swift test suite for the gate with a throwaway app home, queued behind other
# heavy Mac jobs. The tests never see the real app data folder.
#
#   scripts/gate-swift-test.sh [extra swift test arguments]
#
# The MLX tests that run a real (tiny) model need MLX's Metal kernels beside the test bundle's binary, where MLX
# looks first. SwiftPM cannot put them there (a file added to the bundle fails its code signing on the next build),
# so the tests are built first, mlx.metallib is copied in for the run and taken out again afterwards. Without a
# metallib (none built yet: scripts/build-mlx-metallib.sh) those tests are skipped, and this script says so.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -z "${HUSHY_GATE_TEST_INNER:-}" ]; then
    HOME_DIR="$(mktemp -d "${TMPDIR:-/tmp}/hushy-gate-home.XXXXXX")"
    trap 'rm -rf -- "${HOME_DIR:?}"' EXIT
    status=0
    HUSHY_GATE_TEST_INNER=1 HUSHY_HOME="$HOME_DIR" MURMUR_HOME="$HOME_DIR" \
        scripts/mac-heavy.sh gate-swift-test bash "$0" "$@" || status=$?
    exit "$status"
fi

swift build -j 4 --build-tests
BIN="$(swift build --show-bin-path)"
COMMON="$(cd "$(git rev-parse --git-common-dir)/.." && pwd)"
LIB="$(ls -t .build/mlx-metallib/*/mlx.metallib "$COMMON"/.build/mlx-metallib/*/mlx.metallib 2>/dev/null | head -1 || true)"
PLACED=""
if [ -n "$LIB" ]; then
    for bundle in "$BIN"/*.xctest; do
        [ -d "$bundle/Contents/MacOS" ] || continue
        cp "$LIB" "$bundle/Contents/MacOS/mlx.metallib"
        PLACED="$PLACED $bundle/Contents/MacOS/mlx.metallib"
    done
else
    echo "gate-swift-test: no mlx.metallib built (scripts/build-mlx-metallib.sh); MLX model tests are skipped" >&2
fi
trap 'for f in $PLACED; do rm -f "$f"; done' EXIT
swift test --skip-build "$@"
