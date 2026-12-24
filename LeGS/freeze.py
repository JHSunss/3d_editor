"""Freeze Stage1 and the list of permitted training views. No CUDA dependencies."""
import argparse
import csv
import hashlib
import json
import math
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image
from colmap_io import read_intrinsics_binary, read_extrinsics_binary, read_points3D_binary, qvec2rotmat
from geometry import enu, align


METHODS = ("v1", "v4", "v2", "v3", "v5")
PROTOCOL = dict(
    mode="A",
    iterations=30000,
    resolution=2,
    llffhold=8,
    eval=True,
    baseline="Inria",
    baseline_densify_grad_threshold=0.0002,
    grad_thresh=0.0001,
    grad_abs_thresh=0.0004,
    mult=0.5,
    densification_interval=100,
    delay_iter_for_reward=50,
    optimizer_type="default",
    data_device="cpu",
    roi_half_xy=2.0,
    seeds=[0, 1, 2],
)
BINS = ("cameras.bin", "images.bin", "points3D.bin")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path, algorithm="sha256"):
    h = hashlib.new(algorithm)
    with Path(path).open("rb") as f:
        for part in iter(lambda: f.read(2**20), b""):
            h.update(part)
    return h.hexdigest()


def atomic(path, data):
    path = Path(path)
    check(not path.is_symlink(), "Output may not be a symbolic link")
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        data = data.encode("utf-8")
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=".report-", suffix=".tmp", dir=path.parent, delete=False
        ) as f:
            tmp = Path(f.name)
            f.write(data)
        tmp.replace(path)
    finally:
        if tmp and tmp.exists():
            tmp.unlink()


def write_json(path, obj):
    data = json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    # Read by the shared dashboard while multiple GPU processes publish cards.
    atomic(path, data)


def read_json(path):
    return json.loads(Path(path).read_bytes())


def separate(output, *inputs):
    out = Path(output).resolve()
    for q in inputs:
        q = Path(q).resolve()
        check(
            not out.is_relative_to(q) and not q.is_relative_to(out),
            "Output and input trees must be separate: " + str(q),
        )


def stage_manifest(root):
    paths = [
        (p.relative_to(root).as_posix(), p)
        for d in ("images", "sparse/0")
        for p in (root / d).rglob("*")
        if p.is_file()
    ]
    rows = []
    for key, p in sorted(paths):
        check(not set(key) & set("\t\n\r"), "Invalid file name")
        rows.append(f"{digest(p, 'md5')}\t{p.stat().st_size}\t{key}\n")
    check(rows, "Stage1 is empty")
    return "".join(rows).encode("utf-8")


def inspect_scene(root):
    sp = root / "sparse" / "0"
    check(
        all((sp / k).is_file() and (sp / k).stat().st_size > 8 for k in BINS),
        "Expected three nonempty binary COLMAP files in sparse/0",
    )
    cams = read_intrinsics_binary(sp / "cameras.bin")
    poses = read_extrinsics_binary(sp / "images.bin")
    xyz, rgb, errors = read_points3D_binary(sp / "points3D.bin")
    check(
        len(xyz) >= 4 and np.isfinite(xyz).all() and np.isfinite(errors).all(),
        "Invalid sparse point cloud",
    )
    check(
        cams
        and all(
            c.model == "PINHOLE" and min(c.params[:2]) > 0 and np.isfinite(c.params).all()
            for c in cams.values()
        ),
        "Require positive finite PINHOLE intrinsics",
    )
    with (sp / "images.bin").open("rb") as f:
        n_images = int.from_bytes(f.read(8), "little")
    check(len(poses) == n_images, "Duplicate registered image IDs")
    names, centers, dims = [], {}, {}
    for x in poses.values():
        n = x.name
        check(
            n == Path(n).name and "\\" not in n and Path(n).suffix.lower() in (".jpg", ".jpeg"),
            "Expected flat JPEG names from COLMAP",
        )
        check(
            x.camera_id in cams and abs(np.linalg.norm(x.qvec) - 1) < 1e-4 and np.isfinite(x.tvec).all(),
            "Invalid camera pose for " + n,
        )
        intr = cams[x.camera_id]
        with Image.open(root / "images" / n) as im:
            check(
                im.size == (intr.width, intr.height) and im.format == "JPEG" and im.mode == "RGB",
                "Check image and PINHOLE dimensions: " + n,
            )
            dims[n] = [round(v / 2) for v in im.size]
        names.append(n)
        centers[n] = -qvec2rotmat(x.qvec).T @ x.tvec
    check(len(names) == len(set(Path(n).stem for n in names)), "Duplicate image stems")
    names.sort()
    check(names == sorted(names, key=lambda n: Path(n).stem), "Ambiguous file vs stem sort")
    files = {
        p.relative_to(root / "images").as_posix()
        for p in (root / "images").rglob("*")
        if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg")
    }
    check(files == set(names), "Unregistered/missing JPEGs. Resolve snapshot ambiguity first.")
    check(len(names) - math.ceil(len(names) / 8) >= 10, "At least ten training cameras required")
    split = dict(
        train=[n for j, n in enumerate(names) if j % 8],
        test=names[::8],
        size_at_res2=dims,
        sparse_points=len(xyz),
        reproj_px=float(errors.mean()),
    )
    return split, centers


def flights_file(filename, train):
    with Path(filename).open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    check(
        len(rows) == len(train) and {r["image"] for r in rows} == set(train),
        "Flights CSV must cover the training split once, without held-out images",
    )
    return {r["image"]: r for r in rows}


def height_strata(train, xyz):
    """Explicit portability option, not a claim of four physical orbits."""
    order = sorted(range(len(train)), key=lambda j: (xyz[j, 2], train[j]))
    center = xyz.mean(0)
    data = {}
    for group, idx in enumerate(np.array_split(order, 4)):
        angles = np.arctan2(xyz[idx, 1] - center[1], xyz[idx, 0] - center[0])
        for k, j in enumerate(idx[np.argsort(angles, kind="stable")]):
            data[train[j]] = dict(group=group, order=k)
    return data


def training_plan(split, centers, photos, flights=None):
    train = split["train"]
    rows = flights_file(flights, train) if flights else {}
    # Map raw photos explicitly when Stage1 names have changed. Never do fuzzy matching.
    raw = []
    for name in train:
        f = photos / (rows.get(name, {}).get("raw") or name)
        check(
            f.resolve().is_relative_to(photos.resolve()) and f.is_file(),
            "Missing or out-of-tree training photo for " + name,
        )
        raw.append(f)
    check(len(set(f.resolve() for f in raw)) == len(raw), "Multiple training views use the same photo")
    try:
        gps = enu(raw)
    except (KeyError, IndexError, TypeError, ValueError, ZeroDivisionError) as e:
        raise ValueError("Missing or malformed training EXIF GPS/altitude") from e
    C = np.array([centers[n] for n in train])
    check(
        np.isfinite(gps).all() and min(np.linalg.matrix_rank(x - x.mean(0)) for x in (gps, C)) >= 2,
        "GPS or camera geometry is degenerate",
    )
    scale, _, _, err = align(C, gps)
    if not flights:
        rows = height_strata(train, gps)
    index = {n: j + 1 for j, n in enumerate(sorted(train + split["test"]))}
    views = []
    has_probe = any(str(r.get("probe", "")).strip() for r in rows.values())
    for j, n in enumerate(train):
        row = rows[n]
        if has_probe:
            check(row.get("probe") in ("0", "1"), "Give 0/1 for all probes, or for none")
        views.append(
            dict(
                name=Path(n).stem,
                id=index[n],
                group=int(row["group"]),
                order=int(row["order"]),
                probe=row.get("probe") == "1",
                enu=gps[j].tolist(),
            )
        )
    groups = sorted({r["group"] for r in views})
    check(groups == list(range(len(groups))) and 2 <= len(groups) <= 8, "Groups must be 0..K-1, 2<=K<=8")
    for g in groups:
        group = sorted((v for v in views if v["group"] == g), key=lambda v: v["order"])
        check(len(group) == len({v["order"] for v in group}), "Duplicate order within flight")
        if not has_probe and len(groups) == 4 and len(group) >= 14:
            for j in range(6):
                group[(2 * j + 1) * len(group) // 12]["probe"] = True
    return dict(
        views=views,
        partition="flight_csv" if flights else "height4",
        rms_m=float(np.sqrt(np.mean(err**2))),
        max_error_m=float(err.max()),
        scale=float(scale),
    )


class ViewPlan:
    def __init__(self, split, meta):
        self.split = split
        self.by_name = {v["name"]: v for v in meta["views"]}
        self.group_by_id = {v["id"]: v["group"] for v in meta["views"]}
        self.probes = {v["id"] for v in meta["views"] if v["probe"]}
        names = sorted(split["train"] + split["test"])
        check(
            split["test"] == names[::8] and split["train"] == [n for i, n in enumerate(names) if i % 8],
            "Split differs from the fixed holdout",
        )
        check(
            len(self.by_name) == len(self.group_by_id) == len(meta["views"]) == len(split["train"])
            and set(self.by_name) == {Path(n).stem for n in split["train"]},
            "Invalid training IDs",
        )
        for v in meta["views"]:
            check(
                1 <= v["id"] <= len(names)
                and Path(names[v["id"] - 1]).stem == v["name"]
                and len(v["enu"]) == 3
                and np.isfinite(v["enu"]).all(),
                "Invalid training metadata",
            )
        groups = sorted(set(self.group_by_id.values()))
        check(groups == list(range(len(groups))) and 2 <= len(groups) <= 8, "Invalid orbit IDs")
        self.groups = [
            [v["id"] for v in sorted(meta["views"], key=lambda v: v["order"]) if v["group"] == g]
            for g in groups
        ]
        self.pool = [[k for k in part if k not in self.probes] for part in self.groups]

    def number(self, cam):
        return self.by_name[cam.image_name]["id"]

    def require_panel(self):
        check(
            len(self.groups) == 4
            and len(self.probes) == 24
            and all(len(a) - len(b) == 6 and len(b) >= 8 for a, b in zip(self.groups, self.pool)),
            "v4/v5 require four frozen groups with six probe and >=8 other train views per group",
        )

    def check_split(self, train, test):
        for key, cams in (("train", train), ("test", test)):
            sizes = {c.image_name: [c.image_width, c.image_height] for c in cams}
            expected = {Path(n).stem: self.split["size_at_res2"][n] for n in self.split[key]}
            check(
                len(cams) == len(sizes) and sizes == expected, "Loaded cameras differ from frozen " + key
            )


def freeze(root, photos, out, scenario, group, flights=None):
    root, photos, out = [Path(p).resolve() for p in (root, photos, out)]
    separate(out, root, photos)
    check(not out.exists(), "Manifest directory already exists")
    split, centers = inspect_scene(root)
    md5 = stage_manifest(root)
    out.mkdir(parents=True, exist_ok=False)
    (out / "stage1_md5.tsv").write_bytes(md5)
    write_json(out / "test_index.json", split)
    write_json(out / "protocol.json", PROTOCOL)
    info = dict(
        scenario=scenario,
        group=group,
        source=str(root),
        photos=str(photos),
        stage1_md5=hashlib.md5(md5).hexdigest(),
        status="ok",
        blocked={},
    )
    try:
        meta = training_plan(split, centers, photos, flights)
        plan = ViewPlan(split, meta)
        write_json(out / "train_views.json", meta)
        info.update(
            partition=meta["partition"],
            gps_rms_m=meta["rms_m"],
            group_sizes=[len(g) for g in plan.groups],
        )
        try:
            plan.require_panel()
        except ValueError as e:
            info["blocked"] = {key: str(e) for key in ("v4", "v5")}
    except (OSError, TypeError, ValueError, KeyError) as e:
        info["blocked"] = {key: str(e) for key in METHODS}
    if info["blocked"]:
        info["status"] = "check_inputs"
    info["sha256"] = {p.name: digest(p) for p in sorted(out.iterdir()) if p.is_file()}
    write_json(out / "manifest.json", info)
    return info


def verify(out, method, root=None):
    out = Path(out)
    info = read_json(out / "manifest.json")
    source = Path(info["source"])
    if root:
        check(source == Path(root).resolve(), "Stage1 path does not match manifest")
    check(method in (*METHODS, "official"), "Unknown method")
    for name, sha in info["sha256"].items():
        check(digest(out / name) == sha, "Manifest changed: " + name)
    check(read_json(out / "protocol.json") == PROTOCOL, "Protocol mismatch")
    actual = stage_manifest(source)
    check(
        actual == (out / "stage1_md5.tsv").read_bytes()
        and hashlib.md5(actual).hexdigest() == info["stage1_md5"],
        "Stage1 changed after freeze",
    )
    if method in info["blocked"]:
        raise ValueError(info["blocked"][method])
    split = read_json(out / "test_index.json")
    if method == "official":
        return info, None
    plan = ViewPlan(split, read_json(out / "train_views.json"))
    if method in ("v4", "v5"):
        plan.require_panel()
    return info, plan


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("-s", "--source", type=Path, required=True)
    p.add_argument("--photos", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--group", required=True)
    p.add_argument("--scenario", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--flights", type=Path)
    g.add_argument(
        "--height4", action="store_true", help="Explicit GPS-height strata, not physical orbit IDs"
    )
    a = p.parse_args()
    info = freeze(a.source, a.photos, a.out, a.scenario, a.group, a.flights)
    print(json.dumps(info, indent=2, ensure_ascii=False))
    if info["blocked"]:
        raise SystemExit(2)
