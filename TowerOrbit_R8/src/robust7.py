"""Sample and probe robustness. Fixed poses, fixed end-face witnesses, no selection from test scores."""
from study7 import *
import pandas as pd

def replicate():
    lock=read(RULES/"freeze7.json")
    keys=["MixU","R7U","R7K","N72","F72U","F64U","F56U","Swap10"]
    menu=[q for q in lock["menu"] if q["id"] in keys]
    assert len(menu)==len(keys)
    save(RULES/"resolution7.json",dict(version=1,sample="all 100 blind layouts, 3 poses each",menu=menu,policy=digest(RULES/"freeze7.json"),
        n=4096,delta=8729453,probes=[2048,512],
        comment="Independent draw + double density. Same seeds for the extra envelope witness set. Extra nested probe count only changes which area points are eligible."))
    runtable("blind7",menu,"redraw",units=False,bands=False,redraw=True,secondary=True)

def summarize():
    f=pd.read_csv(OUT/"first_cases.csv")
    v=pd.read_csv(OUT/"redraw_cases.csv")
    keys=["site","case","plan"]
    rows0=[];changes=[]
    for probe in (2048,512):
        d=v[v.probes==probe].merge(f,on=keys,suffixes=("_b","_a"),validate="1:1")
        assert len(d)==2400
        assert np.allclose(d.sqrt_b,d.sqrt_a) and np.allclose(d.linear_b,d.linear_a)
        assert np.array_equal(d.shell_all_b,d.shell_all_a)
        for k,r in d.groupby("plan"):
            x=r.primary_a;y=r.primary_b
            delta=100.*(y.astype(float)-x.astype(float))
            rows0.append(dict(rule=k,probes=probe,n=len(r),before=int(x.sum()),after=int(y.sum()),new=int((y&~x).sum()),lost=int((x&~y).sum()),
              rate=100.*(x==y).mean(),pp=delta.mean(),whole_before=x.groupby(r.site).min().sum(),whole_after=y.groupby(r.site).min().sum()))
            for tag in ZONES:
                u=r["G_"+tag+"_a"];vv=r["G_"+tag+"_b"];c=r["D_"+tag+"_a"];dd=r["D_"+tag+"_b"]
                changes.append(dict(rule=k,probes=probe,zone=tag,medianG=abs(vv-u).median(),p95G=abs(vv-u).quantile(.95),
                    medianD=abs(c-dd).median(),p95D=abs(c-dd).quantile(.95),flips=((u.ge(80)&c.ge(60))!=(vv.ge(80)&dd.ge(60))).sum()))
    table(OUT/"resample.csv",rows0)
    table(OUT/"resample_by_zone.csv",changes)
    print(pd.DataFrame(rows0).round(2).to_string(index=False))
if __name__=="__main__":
    if "--report" not in sys.argv:replicate()
    summarize()
