"""Report trade-offs from the frozen comparisons. No rule is chosen in this module."""
from report7 import *
from trajectory import INNER,OUTER,REF,motion

def burden(name="first",extra=""):
    d=csvread(name+"_cases");d=d[d.probes==2048].copy()
    fx=csvread(name+"_movement")
    def observed(k):
        a=fx.loc[fx.scenario=="root",["case","plan","nominal_dwell"]]
        m=d.merge(a,on=["plan","case"],validate="1:1")
        return m[m.plan==k].set_index("case")
    recordset=[]
    for base in ["A","MixU"]:
        a=observed(base)
        for k in sorted(d.plan.unique()):
            b=observed(k).reindex(a.index)
            if b.empty or b.primary.isna().any():continue
            for q,key in [(.5,"sqrt"),(1.,"linear")]:
                ref=motion(REF,q)
                factor=(271./70.-229./70.)/(OUTER**q-INNER**q)
                fixed=229./70.-factor*INNER**q
                stop=100*(a.stops-b.stops)*fixed/ref
                one_more=100*(a.nominal_dwell-b.nominal_dwell)/ref
                total=a[key]-b[key]
                move=total-stop-one_more
                if q==1:assert abs(move-100.*1.1*(a.length-b.length)*factor/ref).max()<1.e-6
                for title,mask in [("all",b.index.notna()),("common",a.primary&b.primary)]:
                    if not np.any(mask):continue
                    recordset.append(dict(dataset=name,reference=base,rule=k,q=q,sample=title,n=int(mask.sum()),fixed_pp=stop[mask].mean(),
                           travel_pp=move[mask].mean(),extra_pp=one_more[mask].mean(),net_pp=total[mask].mean(),
                           fraction=100*total[mask].sum()/a.loc[mask,key].sum(),all_cheaper=int((total[mask]>0).sum())))
    dest=record(extra+"energy_split",recordset)
    print(dest.query("rule=='R7U' and sample=='all'").round(3).to_string(index=False),flush=True)
def threshold(labels,extra=""):
    effects=[];coincident=[];shortfall=[];shares=[]
    for dataset in labels:
        if not has(dataset+"_cases"):continue
        d=csvread(dataset+"_cases")
        d=d[d.probes==2048].copy()
        support=np.column_stack([d["G_"+z].values-80 for z in ZONES]+[d["D_"+z].values-60 for z in ZONES])
        other=d.connected&d.ordered&d.shaft_sparse.eq(0)&d.shell_all&d.shaft_blind.eq(0)
        min_gap=np.minimum(np.min(support,1),d.shaft_min-60)
        assert np.array_equal(other&(min_gap>=-1.e-10),d.primary)
        d["stable"]=np.where(other,min_gap,-100.)
        d["ok"]=other
        d["lower"]=min_gap
        for part,trial in subset(dataset,d.group.iloc[0],d):
            a=trial[trial.plan=="MixU"].set_index(["site","case"])
            for k,raw in trial.groupby("plan"):
                b=raw.set_index(["site","case"]).reindex(a.index)
                for gate in [-5.,-2.,-1.,0.,1.,2.,5.]:
                    positive=b.stable>=gate-1.e-10
                    baseline=a.stable>=gate-1.e-10
                    effects.append(dict(dataset=dataset,part=part,rule=k,delta=gate,n=len(b),passing=int(positive.sum()),base=int(baseline.sum()),
                          lost=(baseline&~positive).sum(),extra=(~baseline&positive).sum(),all3=positive.groupby(level=0).min().sum()))
                near=((b.lower.abs()<=1.)&b.ok).sum()
                shares.append(dict(dataset=dataset,part=part,rule=k,n=len(b),passed=b.primary.sum(),near_within1=near,
                    just_above=((b.lower<=1.)&b.primary).sum(),just_below=((b.lower>=-1)&~b.primary&b.ok).sum(),
                    margin_median=b.lower.median(),p05=b.lower.quantile(.05),min_observed=b.lower.min()))
                for (site,case),r in b[a.primary&~b.primary].iterrows():
                    shortfall.append(dict(dataset=dataset,part=part,site=site,case=case,rule=k,reason=r.primary_reason,T=r["T"],
                          new_G_s=r.G_support,new_D_s=r.D_support,new_G_c=r.G_cabinet,new_D_c=r.D_cabinet,
                          new_G_link=r.G_cable,new_D_link=r.D_cable,margin=r.lower,previous=a.loc[(site,case),"lower"]))
                for crit in ["primary","legacy","complete"]:
                    x=b[crit];y=a[crit]
                    coincident.append(dict(dataset=dataset,part=part,rule=k,criterion=crit,cases=len(a),
                        kept=(x&y).sum(),gain=(x&~y).sum(),lost=(~x&y).sum(),lost_sites=(~x&y).groupby(level=0).max().sum(),
                        lost_only_sites=((~x&y).groupby(level=0).max()&~(x&~y).groupby(level=0).max()).sum()))
    t=record(extra+"thresholds",effects)
    record(extra+"gates_margin",shares)
    record(extra+"failed_retentions",shortfall)
    record(extra+"paired_losses",coincident)
    print(t.query("dataset=='first' and rule in ['MixU','R7U','R7K']").pivot(index="delta",columns="rule",values="passing").to_string(),flush=True)
if __name__=="__main__":
    burden()
    threshold(["first","high","mechanisms","back","reference","redraw"])
