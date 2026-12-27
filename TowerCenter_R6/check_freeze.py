"""Check the frozen R6 sources without images, experiment data or third-party modules."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent


def check():
    metadata = json.loads((ROOT / "FREEZE.json").read_bytes())
    locked = json.loads((ROOT / "design/lock_r6a.json").read_bytes())
    release = json.loads((ROOT / "design/release.json").read_bytes())
    if metadata["batch"] != locked["batch"] or release["batch"] != locked["batch"]:
        raise ValueError("Different experiment identifiers")
    texts = metadata["frozen_sources"]
    for key, expected in texts.items():
        src = (ROOT / key).resolve()
        if not src.is_relative_to(ROOT) or not src.is_file():
            raise ValueError(f"Missing or invalid source path: {key}")
        if hashlib.sha256(src.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Frozen file changed: {key}")
    for key, digest in locked["hash"].items():
        if key.endswith(".py") and texts.get(key) != digest:
            raise ValueError(f"Mismatch against pre-evaluation code: {key}")
    print(f"{metadata['batch']}: {len(texts)} frozen files verified")


if __name__ == "__main__":
    check()
