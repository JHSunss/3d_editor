"""Independently reopen IFC and GLB; create editable, collection-separated Blender files.
Only edits the current R5 export tree. No Blender UI, scenes or external applications are reused.
"""
from pathlib import Path
import sys,os,struct,json,time,math,collections
P=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(P/".deps"))
import numpy as np
def load(j):return json.loads(j.read_text(encoding="utf-8-sig"))
def readglb(file):
    raw=file.read_bytes()
    sig,version,size,n,kind=struct.unpack_from("<5I",raw)
    assert sig==0x46546C67 and version==2 and size==len(raw) and kind==0x4E4F534A
    doc=json.loads(raw[20:20+n])
    size,kind=struct.unpack_from("<2I",raw,n+20)
    assert kind==0x004E4942 and size==len(raw)-28-n
    def view(ix):
        s=doc["accessors"][ix];v=doc["bufferViews"][s["bufferView"]]
        result=np.frombuffer(raw,"<f4" if s["componentType"]==5126 else "<u4",v["byteLength"]//4,n+28+v["byteOffset"]).reshape(-1,3)
        return result
    for node in doc["nodes"]:
        that=doc["meshes"][node["mesh"]]["primitives"][0]
        v=view(that["attributes"]["POSITION"])[:,[0,2,1]].astype(float)
        v[:,1]*=-1
        f=view(that["indices"]).astype("i4")
        assert f.max()<len(v)
        yield node["name"],v,f
def check_glb(file,objects):
    geo={};bad=0;worst=0.;vols=[]
    for name,v,f in readglb(file):
        assert name in objects and name not in geo
        exp=objects[name]
        diff=np.abs(np.r_[v.min(0),v.max(0)]-exp["bounds"]).max()
        worst=max(worst,diff)
        assert np.isfinite(v).all() and diff<1.e-5
        a,b,c=(v[f]-v.mean(0)).transpose((1,0,2))
        vol=(np.cross(a,b)*c).sum()/6.
        assert vol>0.,(name,vol)
        vols.append(vol)
        edges=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]])
        assert np.array_equal(np.sort(edges[:,0]*len(v)+edges[:,1]),np.sort(edges[:,1]*len(v)+edges[:,0]))
        geo[name]=(v,f)
    assert set(geo)==set(objects)
    return geo,worst,min(vols)
def ifc_mode():
    import ifcopenshell as ifc, ifcopenshell.geom as geom,ifcopenshell.validate as va
    settings=geom.settings()
    settings.set(settings.USE_WORLD_COORDS,True)
    result=[];seen_global_ids=set()
    for folder in sorted((P/"models").glob("S*")):
        sid=folder.name
        obj=load(folder/"structured_scene.json")
        objects={p["instance_id"]:p for p in obj["objects"]}
        geo,worst,vol=check_glb(folder/(sid+".glb"),objects)
        f=ifc.open(str(folder/(sid+".ifc")))
        logger=va.json_logger()
        va.validate(f,logger)
        assert not logger.statements,str(logger.statements[:1])
        ent={p.Tag:p for p in f.by_type("IfcElement")}
        assert f.schema=="IFC4" and set(ent)==set(geo)
        gids=[o.GlobalId for o in f.by_type("IfcRoot")]
        assert len(gids)==len(set(gids)) and seen_global_ids.isdisjoint(gids)
        seen_global_ids.update(gids)
        link={(q.RelatedElement.Tag,q.RelatingElement.Tag) for q in f.by_type("IfcRelConnectsElements")}
        assert link=={(q["subject"],q["object"]) for q in obj["relations"]}
        err=0.;count=0
        for key,o in ent.items():
            assert o.is_a()==objects[key]["ifc"]
            part=geom.create_shape(settings,o)
            q=np.array(part.geometry.verts).reshape(-1,3)
            assert np.isfinite(q).all() and len(q)>0
            bounds=np.r_[q.min(0),q.max(0)]
            gap=np.max(np.abs(bounds-objects[key]["bounds"]))
            assert gap<.0002,(key,gap)
            err=max(err,gap)
            count+=len(part.geometry.faces)//3
        meta=dict(model=sid,ifc=f.schema,parser=ifc.version,entities=len(geo),validated=True,validation_messages=len(logger.statements),
                same_id=True,geometry_reopened=len(ent),connections=len(link),bbox_glb_m=worst,bbox_ifc_m=err,
                raw_signed_volume_min=vol,triangles_ifc=count,triangles_glb=sum(len(v[1]) for v in geo.values()))
        (folder/"interoperability.json").write_text(json.dumps(meta,indent=2),encoding="utf8")
        result.append(meta)
        print(sid,len(geo),err,worst,flush=True)
    (P/"reports/exchange.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    (P/"reports/federation.json").write_text(json.dumps(dict(files=len(result),ifc_guids=len(seen_global_ids),cross_file_duplicates=0),indent=2),encoding="utf8")
def blend_mode():
    import bpy
    colors=["879da3","efad5a","acbac6","54d7c2","75a8fa","f27777","d1a5ff"]
    results=[]
    for folder in sorted((P/"models").glob("S*")):
        sid=folder.name
        objects={p["instance_id"]:p for p in load(folder/"structured_scene.json")["objects"]}
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene=bpy.context.scene
        scene.name=sid
        scene.unit_settings.system='METRIC'
        scene.unit_settings.scale_length=1
        scene["Scope"]="Geometry and visibility simulation only"
        sets=[]
        for i,k in enumerate(["站坪与基础","机柜与雨棚","塔身与节点","设备外壳","支架与抱杆","线缆","塔顶附件"]):
            co=bpy.data.collections.new(f"{i+1:02d} {k}");scene.collection.children.link(co);sets.append(co)
        for key,v,f in readglb(folder/(sid+".glb")):
            props=objects[key];center=np.array(props["position"])
            body=bpy.data.meshes.new(key);body.from_pydata((v-center).tolist(),[],f.tolist());body.update()
            assert not body.validate(verbose=False)
            ob=bpy.data.objects.new(key,body);ob.location=center.tolist();sets[props["zone"]].objects.link(ob)
            color=colors[props["zone"]];ob.color=tuple((int(color[j:j+2],16)/255.)**2.2 for j in (0,2,4))+(1.,)
            for k in ("category","ifc","label","assumed","note","hang","tilt","azimuth","layer"):
                if k in props:ob[k]=props[k]
            ob["hosts"]="|".join(p["host"] for p in props["topology"])
            ob["anchors"]=json.dumps(props["topology"],ensure_ascii=False)
        from mathutils import Vector
        top=load(folder/"parameters.json")["H"]
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type=="VIEW_3D":
                    space=area.spaces.active;space.overlay.show_floor=False
                    space.shading.type='SOLID';space.shading.color_type='OBJECT';space.shading.light='FLAT'
                    space.region_3d.view_distance=top*1.6
                    space.region_3d.view_location=Vector((0,0,top*.49))
                    space.region_3d.view_rotation=Vector((-1,1,-.28)).to_track_quat("-Z","Y")
                    space.region_3d.view_perspective="ORTHO"
        bpy.context.preferences.filepaths.save_version=0
        target=str(folder/(sid+".blend"))
        bpy.ops.wm.save_as_mainfile(filepath=target,compress=True)
        bpy.ops.wm.open_mainfile(filepath=target,load_ui=False)
        assert set(bpy.data.objects.keys())==set(objects)
        assert len(bpy.context.scene.collection.children)==7
        results.append(dict(id=sid,objects=len(objects),collections=7,reopened=True,version=bpy.app.version_string))
        print(sid,len(objects),flush=True)
    (P/"reports/blender.json").write_text(json.dumps(results,indent=2),encoding="utf-8")
if __name__=="__main__":
    if sys.argv[1]=="ifc":ifc_mode()
    elif sys.argv[1]=="blend":blend_mode()
    else:raise ValueError("use ifc or blend")
