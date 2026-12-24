"""Load exactly the raster ABI used by both feedback and virtual split scoring."""
import json
import sys
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NATIVE = ROOT / ".native"


def activate():
    import torch

    if not __debug__:
        raise RuntimeError("Keep Python assertions enabled for the training checks.")
    if not (NATIVE / "build.json").is_file():
        raise RuntimeError("Run bash build.sh with the same Python and GPU first.")
    sys.path.insert(0, str(NATIVE))
    import diff_gaussian_rasterization_fastgs as fast
    import simple_knn._C as knn
    import fused_ssim_cuda as ssim

    meta = json.loads((NATIVE / "build.json").read_text())
    if not all(Path(m.__file__).resolve().is_relative_to(NATIVE) for m in (fast._C, knn, ssim)):
        raise RuntimeError("Mixed extension installations detected.")
    if not os.environ.get("CUDA_VISIBLE_DEVICES") or torch.cuda.device_count() != 1:
        raise RuntimeError("Make one assigned GPU visible.")
    if (
        getattr(fast._C, "legs_roi_abi", None) != 1
        or torch.__version__ != meta["torch"]
        or torch.version.cuda != meta["cuda"]
        or list(torch.cuda.get_device_capability()) != meta["cc"]
    ):
        raise RuntimeError("Wrong GPU or extension ABI. Rebuild in a fresh checkout.")
    return meta
