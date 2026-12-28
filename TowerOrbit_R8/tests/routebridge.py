"""Cross-language positions, masks, cameras, estimates and hidden-field constraints."""
from pathlib import Path
import sys,subprocess
P=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(P/"src"))
from paths7 import *
def verify(group,source):
    subprocess.run(["node","tests/routebridge.js",group,source],cwd=P,check=True)
    spec=read(ROOT/"rules"/(source+".json"))
    menu=spec if isinstance(spec,list) else spec["menu"]
    dest=CACHE/"bridge"/(group+"_"+source)
    worst={key:0. for key in ["center_m","orientation","step_length_m","q05","q1"]}
    prior_denied=0
    for p in menu:
        x=observe(56,50,45) if p["mode"]=="K" else observe(56)
        for k in ["camera","levels","azimuth","theta","count","id","mast","tower","location","err","wind","waypoint","shift","x","y","operator"]:
            try:plan(p,{**x,k:25})
            except AssertionError:prior_denied+=1
            else:raise AssertionError(p["id"])
    total=npos=frames=no=0
    with dest.with_suffix(".bin").open("rb") as f,dest.with_suffix(".jsonl").open(encoding="utf-8") as jfp:
      for sp in read(ROOT/"data"/(group+".json")):
        for i,v in enumerate(sp["poses"]):
            c=sp["config"];T=c["H"]+c["tip"]+v["gap"]-v["delta"]
            own=np.array([v["offset"]*np.cos(np.deg2rad(v["bearing"])),v["offset"]*np.sin(np.deg2rad(v["bearing"])),T+v["delta"]])
            routes,spec=flights(menu,T,**sp["prior"])
            for name,r in routes.items():
                a=json.loads(next(jfp));no=a["blocked"]
                assert a["name"]==c["id"] and a["index"]==i and a["key"]==name
                assert a["order"]==spec[name]["ordered"]
                assert len(a["counts"])==len(r.turns)
                raw=generate(r);xyz,m1,m2,two=place(raw,own,v["start"],v["pitchErr"])
                yy=np.stack([m1,m2],axis=1).reshape(-1,3,3)[np.c_[np.ones(len(two),bool),two].ravel()]
                cc=np.fromfile(f,"<f8",len(xyz)*3)
                bases=np.fromfile(f,"<f8",len(yy)*9)
                assert a["cost"]["stops"]==len(xyz) and a["cost"]["photos"]==len(yy)
                worst["center_m"]=max(worst["center_m"],abs(cc-xyz.ravel()).max())
                worst["orientation"]=max(worst["orientation"],abs(bases-yy.ravel()).max())
                for k,web,py in [("step_length_m","L","length"),("q05","root","root_pct"),("q1","linear","linear_pct")]:
                    worst[k]=max(worst[k],abs(a["cost"][web]-spec[name]["info"][py]))
                total+=1;frames+=len(yy);npos+=len(xyz)
      assert not f.read(1) and next(jfp,None) is None
    outcome=dict(scenarios=total,stops=npos,exposures=frames,max_numeric_gap=worst,refused_extra_fields=prior_denied+no,source=digest(ROOT/"rules"/(source+".json")))
    assert max(worst.values())<1.e-7
    save(ROOT/"reports"/(group+"_"+source+"_bridge.json"),outcome);print(outcome,flush=True)
if __name__=="__main__":verify(sys.argv[1],sys.argv[2])
