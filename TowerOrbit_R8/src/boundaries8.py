"""Test sensitivity of all original 1 m camera trials to equipment self-exterior and witness count.
Only the six-end assembly guard changes. Geometry, target-area decisions, graph, bands and camera rays stay fixed."""
from study7 import *
from extent_audit import assembly_test
import pandas as pd
def run():
    book=read(RULES/"follow8.json");menu=book["menu"]
    cases=read(RULES/"offset8.json")["poses"];archive={(r["case"],r["plan"]):r for r in rows(OUT/"offset8_cases.csv")}
    units={(r["case"],r["plan"],r["unit"]):int(r["sides"]) for r in rows(OUT/"offset8_units.csv")}
    cache=CACHE/"boundaries8";cache.mkdir(parents=True,exist_ok=True)
    failures=[];effects=[];met=[];tick=time.monotonic()
    for site in ("BlockR","5406"):
        m=scene("archive",site);tri=geometry(m)
        groups=annotate(m);fac,bank=allocate(m,groups)
        for seed in sorted(set(t["seed"] for t in cases if t["block"]==site)):
            base,slots,meta,coverage=assembly_test(m,seed,groups,fac,bank)
            met.extend(coverage);ids=np.array([m["ids"][q[0]] for q in meta]);pts=base["draw"][0]
            for t in [v for v in cases if v["seed"]==seed]:
                case=t["case"];fn=cache/(case+".csv")
                if not fn.exists():
                    H,s,index,st,options,C=prepare7(tri,base,t,menu)
                    logs=[]
                    for i,key in enumerate(options):
                        r=archive[case,key];lo=r["strict"]=="True"
                        for k,sel in slots.items():
                            n,hit=supported_sides(pts,sel,st[i]>=4,.020);ok=hit.all(1)
                            if k=="shell24":
                                assert int(ok.sum())==int(r["complete_boxes"])
                                assert np.array_equal(hit.sum(1),[units[case,key,id0] for id0 in ids])
                                assert (lo and ok.all())==(r["primary"]=="True")
                            if k=="raw24":assert (lo and ok.all())==(r["legacy"]=="True")
                            bad="|".join(ids[~ok]);num=len(ids)
                            logs.append(dict(site=site,case=case,rule=key,seed=seed,version=k,before_boxes=lo,primary=r["primary"]=="True",
                                passed=bool(lo and ok.all()),units=num,complete=int(ok.sum()),failed_sides=6*num-int(hit.sum()),missing=bad))
                    table(fn,logs)
                effects.extend(rows(fn));print(case,len(effects),round(time.monotonic()-tick,1),flush=True)
    assert len(effects)==len(archive)*3
    table(OUT/"endpoints8.csv",effects);table(OUT/"endpoint_exterior8.csv",met)
    f=pd.read_csv(OUT/"endpoints8.csv");records=[]
    for (site,rule,k),r in f.groupby(["site","rule","version"]):
        a=r.passed;b=r.primary
        records.append(dict(site=site,rule=rule,version=k,n=len(r),passed=a.sum(),prior_to_exposure_guard=r.before_boxes.sum(),
                       devices=r.units.sum(),completed=r.complete.sum(),sides_missing=r.failed_sides.sum(),
                       lost=(b&~a).sum(),gained=(~b&a).sum()))
    table(OUT/"endpoints_summary8.csv",records)
    print(pd.DataFrame(records).query("rule in ['MixU','C8U','B8U','F8K']").to_string(index=False))
if __name__=="__main__":run()
