"""CPU structure from motion and local metric alignment of camera centres."""

import math
from pathlib import Path

import numpy as np
from PIL import Image

from .photos import SurveyError


def image_pairs(frames, neighbors=6, exhaustive=False):
    """Match adjacent survey frames and nearby views from other orbits."""
    n = len(frames)
    if n <= 24 or exhaustive:
        return [(i, j) for i in range(n) for j in range(i + 1, n)]
    pairs = {(i, i + offset) for i in range(n) for offset in range(1, neighbors + 1) if i + offset < n}
    for i, f in enumerate(frames):
        candidates = []
        for j, g in enumerate(frames):
            if abs(i - j) <= neighbors:
                continue
            if f.enu is None or g.enu is None:
                continue
            yaw = abs(math.remainder(f.yaw - g.yaw, 360)) if f.yaw is not None and g.yaw is not None else 0
            if yaw > 65:
                continue
            candidates.append((np.linalg.norm(f.enu - g.enu) * (1 + yaw / 40), j))
        for _, j in sorted(candidates)[:neighbors]:
            pairs.add(tuple(sorted((i, j))))
    return sorted(pairs)


def reconstruct(frames, work: Path, threads=3, features=7200, exhaustive=False):
    try:
        import pycolmap as pc
    except ImportError as exc:
        raise SurveyError("Install pycolmap to run photogrammetry.") from exc
    images = (work / "images").resolve()
    db = (work / "features.db").resolve()
    sparse = (work / "sparse").resolve()
    if db.exists() or sparse.exists():
        raise SurveyError("Use a new SfM work directory.")
    sparse.mkdir()
    reader = pc.ImageReaderOptions()
    reader.camera_model = "SIMPLE_RADIAL"
    specs = []
    for f in frames:
        with Image.open(images / (f.id + ".jpg")) as im:
            w, h = im.size
        specs.append((w, h, f.focal_px * w / f.width if f.focal_px else None))
    sizes = {(w, h) for w, h, _ in specs}
    focals = [f for _, _, f in specs if f]
    if focals:
        reader.default_focal_length_factor = float(np.median([f / max(w, h) for w, h, f in specs if f]))
    same = len(sizes) == 1 and (not focals or np.ptp(focals) < np.median(focals) * 0.025)
    if same and focals:
        w, h, _ = specs[0]
        reader.camera_params = f"{np.median(focals):.8f},{w / 2},{h / 2},0"
    extract = pc.FeatureExtractionOptions()
    extract.sift.max_num_features = features
    extract.sift.first_octave = 0
    extract.sift.peak_threshold = 0.0045
    extract.num_threads = threads
    print(f"Extracting visual features from {len(frames)} images", flush=True)
    pc.extract_features(
        db,
        images,
        camera_mode=pc.CameraMode.SINGLE if same else pc.CameraMode.PER_IMAGE,
        reader_options=reader,
        extraction_options=extract,
        device=pc.Device.cpu,
    )
    pairing = pc.ImportedPairingOptions()
    pairs = image_pairs(frames, exhaustive=exhaustive)
    pairfile = (work / "pairs.txt").resolve()
    pairfile.write_text(
        "".join(f"{frames[i].id}.jpg {frames[j].id}.jpg\n" for i, j in pairs), encoding="ascii"
    )
    pairing.match_list_path = pairfile
    pairing.block_size = 100
    match = pc.FeatureMatchingOptions()
    match.num_threads = threads
    print(f"Matching {len(pairs)} image pairs", flush=True)
    pc.match_image_pairs(db, pairing_options=pairing, matching_options=match, device=pc.Device.cpu)
    mapping = pc.IncrementalPipelineOptions()
    mapping.num_threads = threads
    mapping.random_seed = 7
    mapping.ba_global_frames_ratio = 1.22
    mapping.ba_global_points_ratio = 1.25
    mapping.ba_global_max_refinements = 3
    mapping.ba_global_max_num_iterations = 40
    mapping.ba_local_max_num_iterations = 20
    mapping.min_model_size = min(len(frames), 8)
    mapping.max_num_models = 6
    print("Recovering cameras and 3D tracks", flush=True)
    reconstructions = pc.incremental_mapping(db, images, sparse, options=mapping)
    if not reconstructions:
        raise SurveyError("No consistent camera model. Check overlap or try --exhaustive.")
    best = max(reconstructions, key=lambda k: reconstructions[k].num_reg_images())
    return sparse / str(best)


def save_reconstruction(model_path, frames, work):
    """Bundle the local measurements required to re-draw without repeating SfM."""
    import json

    import pycolmap as pc

    from .review import write_review

    model = pc.Reconstruction(model_path)
    cameras = {}
    indexed = {f.id: f for f in frames}
    for ref in sorted(model.reg_image_ids()):
        im = model.images[ref]
        name = Path(im.name).stem
        frame = indexed[name]
        pose = im.cam_from_world()
        cam = im.camera
        if cam.model_name != "SIMPLE_RADIAL" or len(cam.params) != 4:
            raise SurveyError(f"Unsupported intrinsics for {name}: {cam.model_name}")
        cameras[name] = {
            "center": im.projection_center().tolist(),
            "rotation": pose.rotation.matrix().tolist(),
            "params": cam.params.tolist(),
            "width": cam.width,
            "height": cam.height,
            "enu": None if frame.enu is None else frame.enu.tolist(),
        }
    if len(cameras) < 3 or model.num_points3D() < 50:
        raise SurveyError("Too few registered frames or tracks to estimate a station.")
    cams = dict(sorted(cameras.items()))
    points = np.empty((model.num_points3D(), 8), dtype=np.float64)
    for i, pt in enumerate(model.points3D.values()):
        points[i, :3] = pt.xyz
        points[i, 3:6] = pt.color
        points[i, 6:] = pt.error, pt.track.length()
    np.savez_compressed(
        work / "tracks.npz",
        xyz=points[:, :3],
        rgb=points[:, 3:6].astype(np.uint8),
        error=points[:, 6].astype(np.float32),
        views=points[:, 7].astype(np.uint16),
    )
    (work / "cameras.json").write_text(json.dumps(cams, allow_nan=False), encoding="utf-8")
    write_review(work, cams)
    print(f"Registered {len(cams)}/{len(frames)} images, {len(points)} 3D tracks", flush=True)
    return cams
