"""Report stable effects by matching every static camera condition and keeping physical failures."""
from study7 import *
import pandas as pd
def recompute():
    df=pd.read_csv(OUT/"controls_cases.csv")
    original_data=pd.read_csv(ROOT/"origin/test_retest_cases.csv")
    oldreg=original_data[original_data.plan.isin(["A","MixU","MixK","U20","R6U"])]
    x=df.merge(oldreg,on=["case","plan","site"],suffixes=("_n","_r"),validate="1:1")
    assert len(x)==5*180
    checks=["length","sqrt","linear","G","D","margin","shaft_min","outer"]+[a+"_"+k for k in ZONES for a in ("G","D")]
    worst=max((x[k+"_n"]-x[k+"_r"]).abs().max() for k in checks)
    assert worst<1e-8 and np.array_equal(x.legacy,x.shape_all_r)
    equal=["A","MixU","MixK","U20","R6U","Plus5","Plus5H","Plus10","Plus10H","Plus10B","Plus20","Plus20H","Swap5","Swap10","Qtr","Half","HalfBack","Step3","Ramp3","Cascade","N72","N64","N56"]
    assert len(df)==len(equal)*180
    anchor=df[df.plan=="MixU"].set_index("case")
    z=[]
    for rule in equal:
        p=df[df.plan==rule].set_index("case").loc[anchor.index]
        assert len(p)==180
        if rule.startswith(("Plus","Swap")):assert (abs(p.length-anchor.length)<1.e-9).all() and (p.stops==82).all()
        if rule.startswith("Plus"):
            for zone in ZONES:
                for kind in ("G_","D_"):
                    assert (p[kind+zone]+1.e-9>=anchor[kind+zone]).all()
        costs=np.array([p.sqrt.mean(),p.linear.mean()])
        z.append(dict(rule=rule,stops_min=p.stops.min(),stops_max=p.stops.max(),photos_min=p.photos.min(),photos_max=p.photos.max(),
             length=p.length.mean(),cost_lo=costs.min(),cost_hi=costs.max(),worst=max(p.sqrt.max(),p.linear.max()),
             n=len(p),area=int(p.complete.sum()),bands=int(p.strict.sum()),legacy=int(p.legacy.sum()),success=int(p.primary.sum()),
             by_site=int(p.groupby("site").primary.min().sum()),win=int((p.primary&~anchor.primary).sum()),lost=int((~p.primary&anchor.primary).sum()),
             strict_win_old=int((p.legacy&~anchor.legacy).sum()),strict_lost_old=int((~p.legacy&anchor.legacy).sum()),disconnected=int((~p.connected).sum()),
             low_pass=int(p[p["T"]<46].primary.sum()),tall_pass=int(p[p["T"]>=46].primary.sum()),
             **{k+"_miss":int(((p["G_"+k]<80)|(p["D_"+k]<60)).sum()) for k in ZONES}))
    table(OUT/"controls_summary.csv",z)
    save(REPORT/"bridge.json",dict(replayed=len(x),cells=len(x)*len(checks),max_numeric_change=worst,raw24_identical=True,
            strict_now="shell24",old_primary=int(anchor.legacy.sum()),current_primary=int(anchor.primary.sum())))
    print(pd.DataFrame(z)[["rule","cost_lo","cost_hi","area","success","by_site","win","lost","disconnected","support_miss","cable_miss","cabinet_miss"]].round(2).to_string(index=False))
if __name__=="__main__":recompute()
