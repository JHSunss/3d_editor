"""Separate geometric visibility from dimension fit. Same poses, independent surface and triangulation calculations.
Report rank association of schedule-to-schedule changes, never a causal or photographic 3DGS claim."""
from report8 import *
from scipy.stats import spearmanr
def assoc(v,k,z):
    if len(v)<4 or v[k].nunique()<2 or v[z].nunique()<2:return None
    return float(spearmanr(v[k],v[z])[0])
def run(label="blind8"):
    assert label in ("blind8","confirm8")
    prefix="" if label=="blind8" else "confirm_"
    units=csvread(label+"_units").rename(columns={"plan":"rule"})
    obs=csvread(label+"_measurements")
    trials=csvread(label+"_cases").rename(columns={"plan":"rule"})
    joins=["site","case","rule","unit","kind"]
    keys=sorted(set(obs.rule))
    units=units[units.rule.isin(keys)].copy()
    cols=[a+"_"+b for a in ("minor","middle","major") for b in ("lo","hi")]
    units["weak"]=units[cols].min(axis=1)
    units["mean_sides"]=units[cols].mean(axis=1)
    table1=[];table2=[];table3=[];table4=[]
    for cond in ["all","no_fin_matches"]:
        data=obs[(obs.assumption==cond)|(~obs.finned)].copy()
        data["err"]=pd.to_numeric(data.dimension_error_mm,errors="coerce")
        merged=data.merge(units,on=joins,validate="1:1")
        assert len(merged)==len(data)==len(units)
        for (k,kind),g in merged.groupby(["rule","kind"]):
            t=g[g.complete]
            table1.append(dict(rule=k,condition=cond,kind=kind,n=len(g),box_ok=len(t),fit20=g.pass20.sum(),box_and_20=t.pass20.sum(),
                missed_20_when_supported=(~t.pass20).sum(),rate_when_supported=100*t.pass20.mean(),
                six_weak_vs_error=assoc(g.dropna(subset=["err"]),"weak","err"),supported_count_vs_error=assoc(g.dropna(subset=["err"]),"mean_sides","err")))
        for k,g in merged.groupby("rule"):
            t=g[g.complete]
            table1.append(dict(rule=k,condition=cond,kind="all",n=len(g),box_ok=len(t),fit20=g.pass20.sum(),box_and_20=t.pass20.sum(),
                missed_20_when_supported=(~t.pass20).sum(),rate_when_supported=100*t.pass20.mean(),
                six_weak_vs_error=assoc(g.dropna(subset=["err"]),"weak","err"),supported_count_vs_error=assoc(g.dropna(subset=["err"]),"mean_sides","err")))
        base=merged.groupby(["site","case","rule"]).agg(n=("unit","size"),med=("err","median"),maxerr=("err","max"),
          fit=("pass20","mean"),weak=("weak","mean"),avg_support=("mean_sides","mean"),sides=("complete","mean")).reset_index()
        cases=base.merge(trials[["site","case","rule","G","D","G_device","D_device","primary","margin","T"]],on=["site","case","rule"],validate="1:1")
        assert len(cases)==(300 if label=="blind8" else 240)*len(keys)
        for k,v in cases.groupby("rule"):
            for metric in ("G","D","G_device","D_device","margin","avg_support"):
                table2.append(dict(condition=cond,rule=k,proxy=metric,n=len(v),sites=v.site.nunique(),rho_20=assoc(v,metric,"fit"),rho_median_error=assoc(v,metric,"med")))
        for key,control in [("C8U","MixU"),("C8K","MixU"),("C8U","B8U"),("C8K","B8K"),("C8U","F8U"),("C8K","F8K"),("C8K","C8U"),("B8U","MixU"),("B8U","R7U"),("F8U","MixU"),("B8K","B8U"),("B8K","R7K"),("F8K","B8K")]:
            if key not in keys or control not in keys:continue
            a=cases[cases.rule==key].set_index("case");b=cases[cases.rule==control].set_index("case").loc[a.index]
            for metric in ("G","D","G_device","D_device","margin","avg_support"):
                g=pd.DataFrame(dict(site=a.site,delta_proxy=a[metric]-b[metric],delta20=100*(a.fit-b.fit),delta_mm=a.med-b.med))
                both=(a.primary&b.primary)
                for subset,v in [("all",g),("common",g[both])]:
                    px=v.delta_proxy;dy=v.delta20;sel=(abs(px)>1.e-8)&(abs(dy)>1.e-8)
                    per=v.groupby("site")[["delta_proxy","delta20","delta_mm"]].mean()
                    table3.append(dict(condition=cond,rule=key,control=control,subset=subset,proxy=metric,n=len(v),sites=len(per),
                       avg_delta_20=dy.mean(),rho_changes_20=assoc(per,"delta_proxy","delta20"),rho_changes_mm=assoc(per,"delta_proxy","delta_mm"),
                       non_ties=sel.sum(),direction_agreement=100*(px[sel]*dy[sel]>0).mean(),up_proxy_down_fit=((px>1e-8)&(dy< -1e-8)).sum(),
                       up_proxy=((px>1e-8)).sum()))
            for kind,frame in [("all",merged),("radio",merged[merged.kind=="radio"]),("panel",merged[merged.kind=="panel"])]:
                ix=["case","site","unit"]
                x=frame[frame.rule==key].set_index(ix);y=frame[frame.rule==control].set_index(ix).loc[x.index]
                for mm in (10,20,50):
                    s=x.err<=mm;t=y.err<=mm
                    z=(100*(s.astype(float)-t.astype(float))).groupby(level="site").mean()
                    pp,l,h=boots(z,cond+key+control+kind+str(mm))
                    table4.append(dict(condition=cond,rule=key,control=control,kind=kind,mm=mm,n=len(x),sites=len(z),new=(s&~t).sum(),lost=(~s&t).sum(),measured=s.sum(),
                         baseline=t.sum(),d_pp=100*(s.mean()-t.mean()),site_pp=pp,lo95=l,hi95=h))
    record(prefix+"six_and_fit8",table1);record(prefix+"association8",table2);record(prefix+"association_delta8",table3);record(prefix+"dimensions_delta8",table4)
    print(pd.DataFrame(table3).query("condition=='all' and proxy=='D_device' and subset=='all'").round(3).to_string(index=False))
if __name__=="__main__":run(sys.argv[1] if len(sys.argv)>1 else "blind8")
