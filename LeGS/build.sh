#!/usr/bin/env bash
# Compile all extensions together inside this checkout. No changes to the baseline env.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
ROOT=$(pwd -P)
PY=${PYTHON:-python}
export PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1
: "${CUDA_VISIBLE_DEVICES:?Select one available GPU first}"
if [[ -e "$ROOT/.native" || -L "$ROOT/.native" ]]; then
  echo "This tree already has a build. Use a fresh checkout for another PyTorch/CUDA ABI." >&2
  exit 1
fi
if [[ -z ${CUDA_HOME:-} ]]; then
  CUDA_HOME=$(dirname "$(dirname "$(command -v nvcc)")")
fi
export CUDA_HOME
export PATH="$CUDA_HOME/bin:$PATH"
export MAX_JOBS=${MAX_JOBS:-4}
cap=$("$PY" - <<'PY'
import torch, sys
assert sys.version_info >= (3, 10)
assert torch.cuda.device_count() == 1, "select exactly one GPU"
assert torch.version.cuda and hasattr(torch.amp, "autocast")
print("%d.%d" % torch.cuda.get_device_capability(0))
PY
)
export TORCH_CUDA_ARCH_LIST=$cap
echo "Building on $cap with $CUDA_HOME and $PY"
"$CUDA_HOME/bin/nvcc" --version
stage=$(mktemp -d "$ROOT/.native-build.XXXXXXXX")
mkdir -p "$stage/tmp" "$stage/packages"
export TMPDIR="$stage/tmp"
cp -R submodules "$stage/src"
"$PY" -m pip install --no-deps --no-index --no-build-isolation --no-cache-dir --no-compile \
  --target "$stage/packages" "$stage/src/simple-knn" "$stage/src/fused-ssim" \
  "$stage/src/diff-gaussian-rasterization_fastgs"
"$CUDA_HOME/bin/nvcc" -arch="sm_${cap/./}" -std=c++17 -O3 -lineinfo --shared \
  -Xcompiler -fPIC methods/v4/score.cu -o "$stage/packages/v4_tiles.so"
"$PY" -B - "$stage/packages" <<'PY'
import sys, json, ctypes, torch
from pathlib import Path
p = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(p))
import simple_knn._C as knn, fused_ssim_cuda as ssim
import diff_gaussian_rasterization_fastgs as fast
assert all(Path(m.__file__).resolve().is_relative_to(p) for m in (knn, ssim, fast._C))
assert fast._C.legs_roi_abi == 1
_ = ctypes.CDLL(str(p / "v4_tiles.so")).trial
d = dict(torch=torch.__version__, cuda=torch.version.cuda,
         cc=list(torch.cuda.get_device_capability(0)), python=sys.version.split()[0], abi=1)
(p / "build.json").write_text(json.dumps(d, indent=2) + "\n")
print(d)
PY
"$PY" - "$stage" "$ROOT" <<'PY'
import sys, shutil
from pathlib import Path
stage, root = [Path(p).resolve() for p in sys.argv[1:]]
assert stage.parent == root and stage.name.startswith(".native-build.")
assert not (root / ".native").exists()
(stage / "packages").rename(root / ".native")
shutil.rmtree(stage)
PY
echo "Ready: $ROOT/.native"
