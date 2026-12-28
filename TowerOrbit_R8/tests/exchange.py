"""Optional independent re-opening of the generated examples."""
from pathlib import Path
import sys,os,json,subprocess
P=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(P/"tools"))
sys.path.insert(0,str(P.parent/"TowerOrbit_R5/.deps"))
from formats import check_glb,load
import ifcopenshell,ifcopenshell.validate as va
if __name__=="__main__":
    subprocess.run(["node","tools/sample_models.js"],cwd=P,check=True)
    result=[]
    gids=set()
    for folder in sorted((P/"models").iterdir()):
        if not folder.is_dir():continue
        name=folder.name;doc=load(folder/"structured_scene.json")
        parts={v["instance_id"]:v for v in doc["objects"]}
        geom,err,vol=check_glb(folder/(name+".glb"),parts)
        data=ifcopenshell.open(str(folder/(name+".ifc")))
        log=va.json_logger();va.validate(data,log)
        assert not log.statements,log.statements[:1]
        assert {x.Tag for x in data.by_type("IfcElement")}==set(parts)==set(geom)
        pairs={(v.RelatedElement.Tag,v.RelatingElement.Tag) for v in data.by_type("IfcRelConnectsElements")}
        assert pairs=={(v["subject"],v["object"]) for v in doc["relations"]}
        all_ids=[x.GlobalId for x in data.by_type("IfcRoot")]
        assert len(set(all_ids))==len(all_ids) and set(all_ids).isdisjoint(gids)
        gids.update(all_ids)
        cameras=load(folder/"cameras.json");baseline=load(folder/"cameras_MixU.json")
        assert len(cameras["poses"]) in [96,102,104] and len(baseline["poses"])==104
        assert len(load(folder/"cameras_F8U.json")["poses"])==104 and len(load(folder/"cameras_R7U.json")["poses"])==102
        result.append(dict(id=name,objects=len(parts),relations=len(pairs),max_GLBBounds_m=float(err),IFC_schema=data.schema,validation_errors=0))
        print(result[-1],flush=True)
    (P/"reports/exchange.json").write_text(json.dumps(result,indent=2),encoding="utf8")
