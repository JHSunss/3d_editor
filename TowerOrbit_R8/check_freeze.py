"""Offline integrity check for the public source, policy locks and R1-R8 article. Python stdlib only."""
from pathlib import Path
import hashlib
import json
import re
import runpy

ROOT = Path(__file__).resolve().parent


def digest(name):
    p = ROOT / name
    if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(ROOT):
        raise ValueError("Missing or invalid frozen file: " + name)
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8-sig"))


def check():
    meta = read("FREEZE.json")
    require(meta["project"] == "TowerOrbit" and meta["version"] == "R8", "Unexpected project")
    sources = meta["frozen_sources"]
    reports = {"evolution/" + k: v for k, v in meta["evolution_sources"].items()}
    extras = meta["public_support"]
    keys = {**sources, **reports, **extras}
    require(len(keys) == len(sources) + len(reports) + len(extras), "Overlapping manifests")
    for name, expected in sorted(keys.items()):
        require(digest(name) == expected, "Frozen bytes changed: " + name)
    main = read(meta["primary"]["lock"])
    follow = read(meta["confirmation"]["lock"])
    require(main["created"] == meta["primary"]["locked_utc"], "Initial lock timestamp differs")
    require(follow["created"] == meta["confirmation"]["locked_utc"], "Confirmation timestamp differs")
    select = read("rules/selection8.json")
    groups = read("rules/cohorts8.json")
    extra = read("rules/confirm_cohort8.json")
    for original, local in [
        (main["source"], "rules/selection8.json"),
        (main["protocol"], "rules/registration8.json"),
        (main["methods"], "src/lock8.py"),
        (select["inputs"], "rules/cohorts8.json"),
        (select["old"], "rules/registration8.json"),
        (follow["reference"], "rules/freeze8.json"),
        (groups["code"], "tools/cohort8.js"),
        (groups["frames"], "src/frames8.js"),
        (extra["code"], "tools/confirm8.js"),
        (read("rules/sequence8.json")["motion"], "src/economics7.py"),
        (read("rules/dev8.json")["program"], "src/short8.py")
    ]:
        require(digest(local) == original, "Original lock does not match: " + local)
    population = {v["key"]: v["hash"] for v in groups["groups"]}
    population["twin8"] = groups["twin"]
    require(all(population[k] == v for k, v in main["cohorts"].items()), "Primary cohort mismatch")
    require(follow["cohort"] == extra["groups"][0]["hash"], "Confirmation cohort mismatch")
    presets = {q["id"]: q for q in main["menu"]}
    branches = {q["id"]: q for q in follow["menu"]}
    for suffix in "UK":
        c = branches["C8" + suffix]
        require(c["trigger"] == 44, "Mark threshold changed")
        require(c["rings7"] == presets["F8U"]["rings7"], "Lower branch changed")
        require(c["alt"] == presets["B8" + suffix]["alt"], "Upper branch changed")
    require((follow["primary"], follow["known"]) == ("C8U", "C8K"), "Different follow-up")
    article = ROOT / "evolution/TowerOrbit_R1-R8.html"
    portable = runpy.run_path(str(ROOT / "evolution/standalone.py"))["standalone"]
    require(article.read_bytes() == portable(), "Standalone article differs")
    html = article.read_text(encoding="utf-8")
    table = json.loads(re.search(r"^const flights=(.+);$", html, re.M)[1])
    require(len(table) == 46 and all(pair[:2] == ([82, 104] if float(t) < 44 else [74, 102])
                                   for t, pair in table.items()), "Article rule mismatch")
    print(f"TowerOrbit R8 OK: {len(sources)} frozen project files, {len(reports)} original article "
          f"files, {len(extras)} public support files, {len(table)} height examples.")


if __name__ == "__main__":
    check()
