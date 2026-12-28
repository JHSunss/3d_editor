"""Check the R8-B snapshot with only the Python standard library."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PIN = "3d41351ebc42a783895334cf0bf1c8c5624b0841e8146ad62ccab5a8630de870"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check():
    manifest = ROOT / "FREEZE.json"
    if digest(manifest) != PIN:
        raise ValueError("Unexpected freeze manifest")
    frozen = json.loads(manifest.read_bytes())
    sources = frozen["frozen_sources"]
    reports = frozen["frozen_reports"]
    for name, wanted in {**sources, **reports}.items():
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or not path.is_file() or digest(path) != wanted:
            raise ValueError(f"Missing or changed snapshot file: {name}")

    # Some original hashes are private camera/material inputs. Only the
    # archived code, selected metadata, and report files are shipped.
    for name in ("capture", "native_protocol", "policy8", "policy8b"):
        plan = json.loads((ROOT / "design" / (name + ".json")).read_bytes())
        for path, wanted in plan["sources"].items():
            if path.endswith((".py", ".cjs")) or path in sources:
                if sources.get(path) != wanted:
                    raise ValueError(f"Original lock mismatch: {path}")
    if plan["version"] != "r8-b" or plan["utc"] != frozen["experiment_locked_utc"]:
        raise ValueError("Incorrect R8-B lock")
    print(f'{frozen["version"]}: {len(sources)} frozen files and {len(reports)} reports verified')


if __name__ == "__main__":
    check()
