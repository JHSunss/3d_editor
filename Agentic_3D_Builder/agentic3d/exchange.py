"""Author IFC4 members and properties from the same metric scene as Blender.
Extrude physical cross sections. Use tessellations for routed sweeps.
"""
import math
import uuid
from collections import defaultdict

import ifcopenshell as ifc
import ifcopenshell.geom
import ifcopenshell.validate
import numpy as np

from .common import unit, read_document, write_document, write_table
from .geometry import rgb

Z = np.array([0.0, 0.0, 1.0])


def ar(v):
    return np.asarray(v, dtype=float)


def mapping(a):
    id = a["id"]
    g = a["group"]
    if g == "antenna":
        return "IfcCommunicationsAppliance", "ANTENNA"
    if g == "radio":
        return "IfcCommunicationsAppliance", "USERDEFINED"
    if g == "legs":
        return "IfcColumn", "COLUMN"
    if g == "web":
        return "IfcMember", "BRACE" if id.startswith("WEB-") else "MEMBER"
    if g == "posts":
        return "IfcMember", "POST"
    if g == "joint":
        return "IfcDiscreteAccessory", "SHOE" if id.startswith("SHOE") else "USERDEFINED"
    if g == "support" or id.startswith("CL-"):
        return "IfcDiscreteAccessory", "BRACKET"
    if id.startswith("TRAY-") or id.startswith("ROUTE-"):
        return "IfcCableCarrierSegment", "CABLELADDERSEGMENT"
    if g == "feed":
        return "IfcCableSegment", "CABLESEGMENT"
    if id.startswith("PAD-"):
        return "IfcFooting", "PAD_FOOTING"
    if id.startswith("SLAB-"):
        return "IfcSlab", "BASESLAB"
    if id.startswith("FENCE-"):
        return "IfcRailing", "USERDEFINED"
    if id.startswith("ELEC-"):
        return "IfcElectricDistributionBoard", "USERDEFINED"
    if id in ("LIGHT", "BEACON"):
        return "IfcLightFixture", "USERDEFINED"
    return "IfcBuildingElementProxy", "USERDEFINED"


def nums(p):
    return np.round(ar(p), 9).tolist()


def gen(plan, out):
    def guid(key):
        namespace = plan.get("project_id", plan["title"])
        return ifc.guid.compress(uuid.uuid5(uuid.NAMESPACE_URL, namespace + "/" + key).hex)

    import bpy

    bpy.ops.wm.open_mainfile(filepath=str(out / "model.blend"))
    objects = {o["id"]: o for o in bpy.context.scene.objects if "id" in o}
    metrics = read_document(out / "blender_check.json")["measurements"]
    f = ifc.file(schema="IFC4")
    E = f.create_entity

    def pt(q):
        return E("IfcCartesianPoint", nums(q))

    def axis(n):
        return E("IfcDirection", nums(unit(n)))

    def placement(p, B=np.eye(3)):
        return E("IfcAxis2Placement3D", pt(p), axis(B[:, 2]), axis(B[:, 0]))

    def local(p, B=np.eye(3), parent=None):
        return E("IfcLocalPlacement", parent, placement(p, B))

    def assign(name, props, parent, key):
        pset = E(
            "IfcPropertySet",
            guid("pset/" + key + "/" + name),
            None,
            name,
            None,
            [
                E("IfcPropertySingleValue", k, None, E(typ, v), None)
                for k, typ, v in props
                if v is not None
            ],
        )
        E(
            "IfcRelDefinesByProperties",
            guid("relset/" + key + "/" + name),
            None,
            None,
            None,
            [parent],
            pset,
        )

    frame = E(
        "IfcGeometricRepresentationContext",
        None,
        "Model",
        3,
        1e-6,
        placement([0, 0, 0]),
        None
        if plan["rotation"] is None
        else E(
            "IfcDirection",
            [math.sin(math.radians(plan["rotation"])), math.cos(math.radians(plan["rotation"]))],
        ),
    )
    units = E(
        "IfcUnitAssignment",
        [
            E("IfcSIUnit", None, a, None, b)
            for a, b in [
                ("LENGTHUNIT", "METRE"),
                ("AREAUNIT", "SQUARE_METRE"),
                ("VOLUMEUNIT", "CUBIC_METRE"),
                ("PLANEANGLEUNIT", "RADIAN"),
            ]
        ],
    )
    project = E(
        "IfcProject",
        GlobalId=guid("project"),
        Name=plan["title"],
        Description=plan.get("source", "Reviewed metric model"),
        RepresentationContexts=[frame],
        UnitsInContext=units,
    )
    site = E(
        "IfcSite",
        GlobalId=guid("site"),
        Name=plan["title"],
        CompositionType="ELEMENT",
        ObjectPlacement=local([0, 0, 0]),
    )
    E("IfcRelAggregates", guid("site/rel"), None, None, None, project, [site])
    assign(
        "A3D_Survey",
        [
            ("Source", "IfcLabel", plan.get("source", "Reviewed metric scene")),
            ("MetresPerUnit", "IfcReal", plan["metres_per_unit"]),
            ("RotationToENU_deg", "IfcReal", plan["rotation"]),
            ("VerticalReference", "IfcText", plan["datum"]),
            (
                "Caution",
                "IfcText",
                "For review only. Verify against independent control before engineering use.",
            ),
        ],
        site,
        "site",
    )
    styles = {}
    materials = {}
    for k, (hx, _, _, nm) in plan["palette"].items():
        co = E("IfcColourRgb", None, *rgb(hx).tolist())
        r = E("IfcSurfaceStyleShading", co, 0.0)
        styles[k] = E("IfcSurfaceStyle", nm, "BOTH", [r])
        materials[k] = E("IfcMaterial", nm)

    def outline(t):
        tag = t["tag"]
        if tag == "rect":
            return E("IfcRectangleProfileDef", "AREA", None, None, t["w"], t["t"])
        if tag == "pipe":
            return E("IfcCircleHollowProfileDef", "AREA", None, None, t["r"], t["g"])
        if tag == "round" and t["k"] > 8:
            return E("IfcCircleProfileDef", "AREA", None, None, t["r"])
        if "poly" in t:
            xy = ar(t["poly"])
        else:
            angles = np.arange(t["k"]) * 2 * np.pi / t["k"]
            xy = np.c_[np.cos(angles), np.sin(angles)] * t["r"]
        pp = [pt(x) for x in xy]
        poly = E("IfcPolyline", pp + [pp[0]])
        return E("IfcArbitraryClosedProfileDef", "AREA", tag, poly)

    products = {}
    families = defaultdict(list)
    mater = defaultdict(list)
    Odir = axis(Z)
    for a in plan["objects"]:
        id = a["id"]
        c = ar(a["center"])
        R = ar(a.get("R", np.eye(3)))
        solids = []
        mats = []
        tess = any(t["tag"] == "sweep" for t in a["solids"])
        if tess:
            # Closed curve tessellation from the saved topology avoids unsupported bent sweeps.
            bm = objects[id].data
            bm.calc_loop_triangles()
            xyz = np.empty(len(bm.vertices) * 3, "f")
            bm.vertices.foreach_get("co", xyz)
            xyz = xyz.reshape(-1, 3).astype("d")
            tri = np.empty(len(bm.loop_triangles) * 3, "i")
            bm.loop_triangles.foreach_get("vertices", tri)
            tri = tri.reshape(-1, 3)
            mi = np.empty(len(tri), "i")
            bm.loop_triangles.foreach_get("material_index", mi)
            for m0, m in enumerate(bm.materials):
                sel = tri[mi == m0]
                if not len(sel):
                    continue
                indices, remap = np.unique(sel.ravel(), return_inverse=True)
                xyzlist = E("IfcCartesianPointList3D", nums(xyz[indices]))
                solids.append(
                    E(
                        "IfcTriangulatedFaceSet",
                        xyzlist,
                        None,
                        True,
                        (remap.reshape(-1, 3) + 1).tolist(),
                        None,
                    )
                )
                mats.append(str(m["code"]))
        else:
            for t in a["solids"]:
                frame0 = ar(t["B"])
                rel = R.T @ frame0
                ll = R.T @ (ar(t["c"]) - c) - rel[:, 2] * t["h"] / 2
                solid = E("IfcExtrudedAreaSolid", outline(t), placement(ll, rel), Odir, t["h"])
                solids.append(solid)
                mats.append(t["m"])
        for solid, key in zip(solids, mats):
            E("IfcStyledItem", solid, [styles[key]], None)
        shape = E(
            "IfcShapeRepresentation",
            frame,
            "Body",
            "Tessellation" if tess else "SweptSolid",
            solids,
        )
        shapedef = E("IfcProductDefinitionShape", None, None, [shape])
        typ, pre = mapping(a)
        ob = E(
            typ,
            GlobalId=guid("asset/" + id),
            Name=id + " | " + a["kind"],
            ObjectType=a["kind"],
            Description=a["note"] or a["kind"],
            ObjectPlacement=local(c, R, site.ObjectPlacement),
            Representation=shapedef,
            Tag=id,
            PredefinedType=pre,
        )
        products[id] = ob
        families[a["group"]].append(ob)
        mater[mats[0]].append(ob)
        values = [
            ("InstanceID", "IfcIdentifier", id),
            ("MountedOn", "IfcIdentifier", a["support"]),
            ("Evidence", "IfcText", a["evidence"]),
            ("Assumed", "IfcBoolean", a["assumed"]),
            ("Note", "IfcText", a["note"] or a["kind"]),
        ]
        for k in [
            "near_end",
            "other_end",
            "class_status",
            "attachment",
            "source_face",
            "device",
            "role",
        ]:
            if k in a:
                values.append((k, "IfcLabel", a[k]))
        assign("A3D_Inventory", values, ob, id)
        if "role" in a:
            w, t, h = a["size"]
            z = a["center"][2]
            if a.get("shape") == "disk":
                w, t, h = w, h, w
            v = [
                ("CentreHeight", "IfcLengthMeasure", z),
                ("LocalWidth", "IfcLengthMeasure", w),
                ("BodyDepth", "IfcLengthMeasure", t),
                ("LengthOrDiameter", "IfcLengthMeasure", h),
            ]
            if a["role"] == "antenna":
                v.extend(
                    [
                        ("TrueAzimuth_deg", "IfcReal", a["azimuth_true_deg"]),
                        ("MechanicalDowntilt_deg", "IfcReal", a["mechanical_down_deg"]),
                        ("Sector", "IfcLabel", a["sector"]),
                    ]
                )
                v.extend([("Normal" + k, "IfcReal", q) for k, q in zip("XYZ", a["n"])])
            else:
                lo, hi = metrics[id]["bounds_m"][0][2], metrics[id]["bounds_m"][1][2]
                v.extend(
                    [
                        ("TopHeight", "IfcLengthMeasure", hi),
                        ("BottomHeight", "IfcLengthMeasure", lo),
                    ]
                )
            assign("A3D_SurveyGeometry", v, ob, id)
    for k, prod in families.items():
        group = E("IfcGroup", guid("g/" + k), None, plan["groups"][k], None, k)
        E("IfcRelAssignsToGroup", guid("r/" + k), None, None, None, prod, None, group)
    for k, prod in mater.items():
        E(
            "IfcRelAssociatesMaterial",
            guid("mat/" + k),
            None,
            "Primary finish",
            None,
            prod,
            materials[k],
        )
    E(
        "IfcRelContainedInSpatialStructure",
        guid("containment"),
        None,
        None,
        None,
        list(products.values()),
        site,
    )
    for a in plan["objects"]:
        k = a["support"]
        if k in products:
            E(
                "IfcRelConnectsElements",
                guid("mount/" + a["id"]),
                None,
                "Support",
                None,
                None,
                products[k],
                products[a["id"]],
            )
    f.header.file_name.name = "model.ifc"
    f.header.file_name.author = ("Agentic 3D Builder",)
    f.header.file_name.organization = ("Site reconstruction",)
    f.header.file_name.originating_system = "Agentic 3D Builder / Blender + IfcOpenShell"
    f.header.file_description.description = ("ViewDefinition [CoordinationView]",)
    f.write(str(out / "model.ifc"))
    print("Saved IFC4", len(products), flush=True)


def check(plan, out):
    import ifcopenshell.util.element as util

    f = ifc.open(str(out / "model.ifc"))
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    obs = {a["id"]: a for a in plan["objects"]}
    raw = read_document(out / "blender_check.json")["measurements"]
    rows = []
    errors = []
    q = f.by_type("IfcElement")
    if len(q) != len(obs) or {o.Tag for o in q} != set(obs):
        raise ValueError("IFC object identity mismatch")
    print("Read back IFC product geometry", len(q), flush=True)
    for o in q:
        a = obs[o.Tag]
        p = util.get_psets(o)
        if p["A3D_Inventory"]["MountedOn"] != a["support"]:
            raise ValueError(f"Wrong support {o.Tag}")
        sh = ifc.geom.create_shape(s, o)
        v = ar(sh.geometry.verts).reshape(-1, 3)
        ntri = len(sh.geometry.faces) // 3
        if not (np.isfinite(v).all() and len(v) > 0 and ntri > 0):
            raise ValueError(f"Invalid IFC geometry {o.Tag}")
        err = max(abs(np.ptp(v, axis=0) - ar(raw[o.Tag]["span_m"])))
        bounds = ar([v.min(0), v.max(0)])
        pos_error = float(np.max(np.abs(bounds - ar(raw[o.Tag]["bounds_m"]))))
        if max(err, pos_error) > 0.009:
            errors.append([o.Tag, "world bounds", err, pos_error])
        if "role" in a:
            rel = (v - ar(a["center"])) @ ar(a["R"])
            d = np.ptp(rel, axis=0)
            if a.get("shape") == "disk":
                d = d[[0, 2, 1]]
            m = p["A3D_SurveyGeometry"]
            if abs(a["center"][2] - m["CentreHeight"]) >= 1e-6:
                raise ValueError(f"Incorrect mount height {o.Tag}")
            if max(abs(d - ar(a["size"]))) > 0.0015:
                errors.append([o.Tag, "local dimensions", d])
        rows.append(
            [
                o.Tag,
                o.GlobalId,
                o.is_a(),
                a["kind"],
                a["support"],
                len(v),
                ntri,
                round(err * 1000, 3),
            ]
        )
    write_table(
        out / "ifc_check.csv",
        ["ID", "GlobalId", "IFC_Class", "类别", "支承", "vertices", "triangles", "world_span_delta_mm"],
        rows,
    )
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f, logger)
    write_document(
        out / "ifc_report.json",
        dict(
            products=len(q),
            schema=f.schema,
            geometries=len(rows),
            structural_errors=[str(t)[:750] for t in logger.statements[:20]],
            diagnostics=len(logger.statements),
            dimension_flags=errors,
            max_span_mm=max(r[-1] for r in rows),
        ),
    )
    if errors or logger.statements:
        raise ValueError("IFC round-trip failed. See ifc_report.json")
