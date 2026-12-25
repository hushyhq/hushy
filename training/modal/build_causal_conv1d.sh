#!/bin/bash
# Build causal-conv1d from source for the H100 only (sm_90). Upstream compiles eight GPU architectures, which
# takes far longer than the build container's few cores allow; the kernels are the same for sm_90.
# CC/CXX: Modal's standalone Python was built with clang, and torch's extension check then rejects the compiler.
set -euo pipefail
export CC=gcc CXX=g++ CAUSAL_CONV1D_FORCE_BUILD=TRUE MAX_JOBS="${MAX_JOBS:-4}"
cd /tmp
git clone --depth 1 --branch v1.7.0 https://github.com/Dao-AILab/causal-conv1d.git
cd causal-conv1d
python - <<'PY'
import re, pathlib
p = pathlib.Path("setup.py"); s = p.read_text()
s2 = re.sub(r'cc_flag\.append\("-gencode"\)\n\s*cc_flag\.append\("arch=compute_(?!90,)\d+,code=sm_\d+"\)', "pass", s)
assert s2.count('"-gencode"') == 1, s2.count('"-gencode"')
import ast; ast.parse(s2)
p.write_text(s2)
print("setup.py patched: sm_90 only")
PY
pip install --no-build-isolation -v . 2>&1 | tail -n 25
python -c 'import causal_conv1d; print("causal_conv1d ok", causal_conv1d.__version__)'
