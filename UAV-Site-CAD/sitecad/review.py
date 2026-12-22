"""Create a self-contained offline point picker; no local or remote server."""

import hashlib
import json
from pathlib import Path

import numpy as np

from .geometry import project


def survey_id(cams):
    canonical = json.dumps(cams, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def write_review(work, cams, candidates=None, transform=None, pending=None):
    views = []
    overlay = {d["id"]: d for d in (candidates or []) + (pending or [])}
    for key, cam in sorted(cams.items()):
        hints = []
        for d in overlay.values():
            pos = (np.asarray(d["center"]) - transform.translation) @ transform.rotation / transform.scale
            u, v = project(cam, pos)
            if 0 <= u < cam["width"] and 0 <= v < cam["height"]:
                hints.append(
                    [d["id"], round(u, 2), round(v, 2), not d.get("evidence") or key in d["evidence"]]
                )
        views.append(dict(id=key, w=cam["width"], h=cam["height"], hints=hints))
    data = json.dumps(views, ensure_ascii=True).replace("<", r"\u003c")
    options = [{"id": d["id"], "frames": d["evidence"]} for d in pending or []]
    rev = hashlib.sha256(json.dumps(options, sort_keys=True).encode()).hexdigest()
    html = Path(__file__).with_name("review.html").read_text(encoding="utf-8")
    (work / "review.html").write_text(
        html.replace("/*CAMERA_LIST*/[]", data)
        .replace('/*SURVEY_ID*/""', json.dumps(survey_id(cams)))
        .replace('/*REVIEW_ID*/""', json.dumps(rev))
        .replace("/*OPTIONS*/[]", json.dumps(options).replace("<", r"\u003c")),
        encoding="utf-8",
    )
