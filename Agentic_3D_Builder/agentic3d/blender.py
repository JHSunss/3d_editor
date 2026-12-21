"""Background Blender writer and independent saved-file readback.

Run only as a worker process. Factory reset is confined to the worker.
"""
from pathlib import Path
import argparse
from itertools import combinations

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

from .common import read_document, write_document, unit, orientation
from .geometry import shape, linear
from .scene import measure, prepare


def initialize(plan):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = plan["title"]
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.unit_settings.length_unit = "METERS"
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.cycles.diffuse_bounces = 2
    sc.cycles.transparent_max_bounces = 3
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.036
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 10
    sc.render.resolution_percentage = 100
    sc.render.resolution_x = 1600
    sc.render.resolution_y = 2000
    sc.render.image_settings.file_format = "PNG"
    sc.render.film_transparent = False
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.filepath = "//preview.png"
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except:
        pass
    sc.view_settings.exposure = -0.10
    sc.world = bpy.data.worlds.new("Cool daylight  /  Studio")
    sc.world.use_nodes = True
    tree = sc.world.node_tree
    nd = tree.nodes
    ls = tree.links
    nd.clear()
    out = nd.new("ShaderNodeOutputWorld")
    out.location = (440, 80)
    mix = nd.new("ShaderNodeMixShader")
    mix.location = (200, 80)
    bg = nd.new("ShaderNodeBackground")
    bg.location = (-60, 80)
    bg.inputs[0].default_value = (0.69, 0.811, 0.973, 1)
    bg.inputs[1].default_value = 0.94
    bg2 = nd.new("ShaderNodeBackground")
    bg2.location = (-60, -100)
    bg2.inputs[0].default_value = (0.061, 0.10, 0.138, 1)
    bg2.inputs[1].default_value = 0.65
    lp = nd.new("ShaderNodeLightPath")
    lp.location = (-60, 430)
    ls.new(lp.outputs[0], mix.inputs[0])
    ls.new(bg.outputs[0], mix.inputs[1])
    ls.new(bg2.outputs[0], mix.inputs[2])
    ls.new(mix.outputs[0], out.inputs[0])

    def col(label):
        c = bpy.data.collections.new(label)
        sc.collection.children.link(c)
        return c

    groups = {k: col(v) for k, v in plan["groups"].items()}
    groups["studio"] = col("Studio")
    sc["Project"] = plan["title"]
    sc["Units"] = "m"
    sc["Origin"] = plan["origin"]
    sc["MetresPerUnit"] = plan["metres_per_unit"]
    if plan["rotation"] is not None:
        sc["TrueNorth_CCW"] = plan["rotation"]
    sc["Datum"] = plan["datum"]
    sc["Source"] = plan.get("source", "Reviewed metric scene")
    for j, (vec, power, col0, sun) in enumerate(
        [
            ((0.65, -0.81, 1.48), 2.15, (1.0, 0.918, 0.796), 0.21),
            ((-0.81, 0.46, 0.5), 1.18, (0.77, 0.875, 1.0), 0.37),
            ((0.4, 1.1, 1.3), 1.05, (0.99, 0.96, 0.94), 0.32),
        ]
    ):
        l = bpy.data.lights.new("Daylight " + str(j + 1), "SUN")
        l.energy = power
        l.color = col0
        l.angle = sun
        ob = bpy.data.objects.new(l.name, l)
        groups["studio"].objects.link(ob)
        ob.location = tuple(np.asarray(vec) * 30)
        ob.rotation_euler = (-Vector(vec)).to_track_quat("-Z", "Y").to_euler()
        ob.hide_set(True)
    mat = {}
    for id, (hx, rough, metal, name) in plan["palette"].items():
        m = bpy.data.materials.new(id + " • " + name)
        mat[id] = m
        m.use_nodes = True
        m.diffuse_color = (*linear(hx), 1)
        m.metallic = metal
        m.roughness = rough
        T = m.node_tree
        nd = T.nodes
        ls = T.links
        bs = nd.get("Principled BSDF")
        bs.inputs["Base Color"].default_value = m.diffuse_color
        bs.inputs["Roughness"].default_value = rough
        bs.inputs["Metallic"].default_value = metal
        if id == "alert":
            bs.inputs["Emission Color"].default_value = (1.0, 0.016, 0.003, 1)
            bs.inputs["Emission Strength"].default_value = 2.6
        if id in [
            "zinc",
            "steel",
            "bright",
            "brown",
            "al",
            "rust",
            "concrete",
            "plinth",
            "base",
            "ground",
            "cream",
            "cast",
            "fin",
            "light",
            "white",
            "tint",
        ]:
            cover = id in ("cream", "white", "cast", "light", "tint")
            gravel = id in ("concrete", "plinth", "base", "ground")
            coord = nd.new("ShaderNodeTexCoord")
            coord.location = (-1086, -12)
            noise = nd.new("ShaderNodeTexNoise")
            noise.location = (-824, -12)
            noise.inputs["Scale"].default_value = 21 if gravel else 16 if cover else 84
            noise.inputs["Detail"].default_value = 4.2
            noise.inputs["Roughness"].default_value = 0.65
            ls.new(coord.outputs["Object"], noise.inputs["Vector"])
            if id != "ground":
                ramp = nd.new("ShaderNodeValToRGB")
                ramp.location = (-530, 316)
                lo, hi = (0.86, 1.04) if cover else (0.48, 1.21)
                for a, b, c in zip(ramp.color_ramp.elements, [lo, hi], [0.239, 0.74]):
                    a.position = c
                    a.color = (*np.clip(linear(hx) * b, 0, 1), 1)
                ls.new(noise.outputs[0], ramp.inputs[0])
                ls.new(ramp.outputs[0], bs.inputs["Base Color"])
            bump = nd.new("ShaderNodeBump")
            bump.location = (-406, -195)
            bump.inputs["Strength"].default_value = (
                0.33 if gravel else 0.073 if not cover else 0.019
            )
            bump.inputs["Distance"].default_value = 0.012 if gravel else 0.0018
            ls.new(noise.outputs[0], bump.inputs["Height"])
            ls.new(bump.outputs[0], bs.inputs["Normal"])
        m["code"] = id
    return sc, groups, mat


def add_object(a, groups, mat):
    v, f, g, paints, lens, seg = shape(a)
    R = np.asarray(a.get("R", np.eye(3)))
    c = np.asarray(a["center"])
    b = (v - c) @ R
    name = a["id"] + "  |  " + a["kind"]
    m = bpy.data.meshes.new(a["id"])
    m.from_pydata(b.tolist(), [], f)
    m.update()
    order = list(dict.fromkeys(paints))
    for k in order:
        m.materials.append(mat[k])
    lookup = {k: i for i, k in enumerate(order)}
    if len(order) > 1:
        m.polygons.foreach_set("material_index", np.int32([lookup[k] for k in paints]))
    m.polygons.foreach_set("use_smooth", np.array(g, dtype=bool))
    o = bpy.data.objects.new(name, m)
    groups[a["group"]].objects.link(o)
    o.rotation_mode = "QUATERNION"
    o.location = c
    o.rotation_quaternion = Matrix(R.tolist()).to_quaternion()
    o.color = mat[order[0]].diffuse_color
    for field in [
        "id",
        "kind",
        "role",
        "group",
        "frame_indices",
        "support",
        "evidence",
        "note",
        "assumed",
        "size",
        "mechanical_down_deg",
        "azimuth_true_deg",
        "sector",
        "source_face",
        "class_status",
        "attachment",
        "near_end",
        "other_end",
        "path_m",
        "device",
        "idx",
        "low",
        "high",
        "bay",
        "side",
        "face",
        "n",
    ]:
        if field in a and a[field] is not None:
            o[field] = a[field]
    o["v_per_piece"] = lens
    o["f_per_piece"] = seg
    if a["group"] in [
        "cab",
        "base",
        "joint",
        "fitting",
        "antenna",
        "radio",
        "legs",
        "web",
        "support",
    ]:
        # Small real edge breaks, with angle limit preserving smooth round profiles.
        mod = o.modifiers.new("Edge break", "BEVEL")
        mod.limit_method = "ANGLE"
        mod.angle_limit = 0.616
        mod.width = (
            0.0017
            if a["group"] in ["cab", "base"]
            else 0.00057
            if a["group"] in ["antenna", "radio"]
            else 0.00042
        )
        mod.segments = 2
        mod.use_clamp_overlap = True
        mod.harden_normals = True
        mod.affect = "EDGES"
    return o


def camera(sc, group, objects):
    """Fit a three-quarter orthographic view to the current model, including its base."""
    all_bounds = np.vstack(
        [[obj.matrix_world @ Vector(p) for p in obj.bound_box] for obj in objects]
    )
    target = (all_bounds.min(0) + all_bounds.max(0)) / 2
    distance = np.linalg.norm(np.ptp(all_bounds, axis=0))
    offset = Vector((0.19, -1.5, 0.48)).normalized()
    cr = bpy.data.cameras.new("Survey")
    cr.type = "ORTHO"
    cr.clip_start = 0.001
    cr.clip_end = 10 * distance + 2
    cam = bpy.data.objects.new("Survey", cr)
    group.objects.link(cam)
    cam.location = Vector(target) + offset * (distance * 2)
    cam.rotation_euler = (-offset).to_track_quat("-Z", "Y").to_euler()
    projected = (all_bounds - target) @ np.array(cam.rotation_euler.to_matrix())
    sx, sy = np.ptp(projected[:, :2], axis=0)
    aspect = sc.render.resolution_x / sc.render.resolution_y
    cr.ortho_scale = max(sx / aspect, sy) * 1.12
    sc.camera = cam
    cam.hide_set(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            view = area.spaces.active
            view.clip_end = cr.clip_end
            view.overlay.show_overlays = False
            view.shading.color_type = "MATERIAL"
            view.shading.show_cavity = True
            region = view.region_3d
            region.view_location = target
            region.view_distance = distance * 0.92
            region.view_rotation = cam.rotation_euler.to_quaternion()
            region.view_perspective = "ORTHO"


def write_scene(plan, out, render):
    sc, groups, mat = initialize(plan)
    objects = [add_object(row, groups, mat) for row in plan["objects"]]
    bpy.context.view_layer.update()
    camera(sc, groups["studio"], objects)
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(
        filepath=str(out / "model.blend"), compress=True, relative_remap=False
    )
    if render:
        sc.render.filepath = str(out / "preview.png")
        sc.render.resolution_percentage = 60
        bpy.ops.render.render(write_still=True)


def _points_and_faces(obj):
    mesh = obj.data
    matrix = np.asarray(obj.matrix_world, dtype=float)
    v = np.empty((len(mesh.vertices), 3), dtype=np.float32)
    mesh.vertices.foreach_get("co", v.ravel())
    v = v @ matrix[:3, :3].T + matrix[:3, 3]
    mesh.calc_loop_triangles()
    f = np.empty((len(mesh.loop_triangles), 3), dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", f.ravel())
    if not len(f) or not np.isfinite(v).all():
        raise ValueError(f"Missing or nonfinite geometry on {obj.name}")
    return v, f


def _panel_pose(row, points, faces, rot):
    # Probe the exposed planar part of the evaluated front, excluding the return edges.
    triangles = points[faces]
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    area = np.linalg.norm(normals, axis=1)
    expected = np.asarray(row["n"])
    projection = triangles.mean(1) @ expected
    sel = (
        (projection > projection.max() - 0.0028)
        & (normals @ expected > 0.999 * area)
        & (area > 1e-9)
    )
    if not sel.any():
        raise ValueError(f"No front face for {row['id']}")
    n = unit(normals[sel].sum(0))
    if np.linalg.norm(n - expected) > 0.002:
        raise ValueError(f"Front face normal mismatch on {row['id']}")
    return orientation(n, rot)


def contact_report(geometry):
    """Report triangle contacts, including expected structural joints, without classifying safety."""
    boxes = {k: (v.min(0), v.max(0)) for k, (v, _) in geometry.items()}
    trees = {}

    def tree(k):
        if k not in trees:
            p, f = geometry[k]
            trees[k] = BVHTree.FromPolygons(
                p.tolist(), f.tolist(), all_triangles=True, epsilon=1e-6
            )
        return trees[k]

    pairs = []
    tested = 0
    for a, b in combinations(geometry, 2):
        l, h = boxes[a]
        m, n = boxes[b]
        if np.any(l > n + 1e-5) or np.any(m > h + 1e-5):
            continue
        tested += 1
        overlap = tree(a).overlap(tree(b))
        if overlap:
            pairs.append([a, b, len(overlap)])
    return {"bbox_candidates": tested, "surface_intersections": pairs}


def readback(plan, out):
    bpy.ops.wm.open_mainfile(filepath=str(out / "model.blend"))
    sc = bpy.context.scene
    if sc.unit_settings.system != "METRIC" or sc.unit_settings.scale_length != 1:
        raise ValueError("Unexpected scene units")
    graph = bpy.context.evaluated_depsgraph_get()
    records = {a["id"]: a for a in plan["objects"]}
    geometry = {}
    measured = {}
    for obj in sc.objects:
        if obj.type != "MESH":
            continue
        key = obj["id"]
        r = records[key]
        if key in geometry or r["support"] != obj["support"] or r["evidence"] != obj["evidence"]:
            raise ValueError(f"Bad instance identity on {key}")
        p, f = _points_and_faces(obj.evaluated_get(graph))
        geometry[key] = (p, f)
        m = measure(r, p)
        if r.get("role") == "antenna":
            m.update(_panel_pose(r, p, f, plan["rotation"]))
        measured[key] = m
    if set(geometry) != set(records):
        raise ValueError("Missing instances in saved scene")
    write_document(
        out / "blender_check.json", {"measurements": measured, "contacts": contact_report(geometry)}
    )


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("plan", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--ifc", action="store_true")
    args = parser.parse_args()
    plan = prepare(read_document(args.plan))
    out = args.out.resolve()
    write_scene(plan, out, args.render)
    readback(plan, out)
    if args.ifc:
        from .exchange import gen, check

        gen(plan, out)
        check(plan, out)


if __name__ == "__main__":
    run()
