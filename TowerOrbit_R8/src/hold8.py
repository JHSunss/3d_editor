"""Fresh distortions and independent masks of the two historical BIMs.
No additional independent towers implied by this experiment."""
from study7 import *
import datetime,itertools
def reserve():
    path=RULES/"perturb8.json";assert not path.exists()
    rng=np.random.default_rng(82255981)
    cases=[]
    for i,name in enumerate(["BlockR","5406"]):
        m=scene("archive",name)
        for j in range(3):
            seed=8663511+100*i+11*j
            h=m["center"];H=m["steel"]
            seq=list(itertools.product([1.,2.5,4.,5.5],[-2.,0.,2.]))
            off=np.tile([.5,1.,1.35],4);rng.shuffle(off)
            # Do not use beam or device coordinates. A rough error pair is common within the repeat.
            eH=[-.9,.1,.9][j];eh=[2.7,-2.7,.3][j]
            for k,(gap,delta) in enumerate(seq):
                t=dict(start=float(rng.uniform(0,360)),bearing=float(rng.uniform(0,360)),offset=off[k],pitchErr=float(rng.uniform(-1.25,1.25)),
                       gap=gap,delta=delta,T=float(m["top"]+gap-delta))
                cases.append(dict(case=name+"_N"+str(12*j+k+1).zfill(2),block=name,pose=t,H=round(H+eH,1),h=min(round(h+eh,1),round(H+eH,1)),seed=seed,Herror=eH,herror=eh))
    save(path,dict(time=datetime.datetime.now(datetime.timezone.utc).isoformat(),poses=cases,
         design="Three new independent areas x 12 crossed nuisance poses per site. h and H errors fixed within each draw. Offset 1.35 m is extrapolation. Calibration exposure disclosed."))
def replay(label,menu):
    tests=read(RULES/"perturb8.json")["poses"]
    tick=time.monotonic();out=[];units=[];heights=[];work=CACHE/"scores"/label
    work.mkdir(exist_ok=True,parents=True)
    sig=hashlib.sha256(json.dumps([menu,tests],sort_keys=True).encode()).hexdigest()
    if (work/"stamp.json").exists():assert read(work/"stamp.json")["hash"]==sig
    save(work/"stamp.json",dict(hash=sig,menu=menu))
    for site in ["BlockR","5406"]:
        m=scene("archive",site);tri=geometry(m)
        for seed in sorted(set(d["seed"] for d in tests if d["block"]==site)):
            task=dict(name=site,n=3072,seed=seed)
            data=panels("archive",task,m,tri,2048,True)
            for test in [u for u in tests if u["seed"]==seed]:
                part=work/test["case"]
                if not part.with_suffix(".done").exists():
                    ev=prepare7(tri,data,test,menu)
                    a,b,c=results7("archive",m,test,data,ev,True,True)
                    for r in a:
                        for field in ("gap","offset","pitchErr","bearing"):r[field]=test["pose"][field]
                        r["hError_m"]=test["herror"];r["steelError_m"]=test["Herror"]
                    for suffix,x in [("csv",a),("units.csv",b),("bands.csv",c)]:table(part.with_suffix("."+suffix),x)
                    part.with_suffix(".done").write_text(sig);del ev
                for suffix,dest in [("csv",out),("units.csv",units),("bands.csv",heights)]:dest.extend(rows(part.with_suffix("."+suffix)))
                print(label,site,test['case'],len(out),round(time.monotonic()-tick,1),flush=True)
    assert len(out)==len(tests)*len(menu)
    table(OUT/(label+"_cases.csv"),out);table(OUT/(label+"_units.csv"),units);table(OUT/(label+"_bands.csv"),heights)
if __name__=="__main__":
    if "reserve" in sys.argv:reserve()
    if "run" in sys.argv:
        lock=read(RULES/"freeze8.json");assert lock["nuisance"]==digest(RULES/"perturb8.json")
        replay("perturb8",lock["menu"])
