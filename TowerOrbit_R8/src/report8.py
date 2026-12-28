"""R8 regime summaries. Retain all paired failures. Uncertainty is clustered by independent layout."""
from core import *
import pandas as pd
import sys
RULES=ROOT/"rules";REPORT=ROOT/"reports";DATA=ROOT/"data"
def csvread(name):
    return pd.read_csv(OUT/(name+".csv"),encoding="utf-8-sig",keep_default_na=False)
def record(name,d):
    f=pd.DataFrame(d) if not isinstance(d,pd.DataFrame) else d
    if len(f):
        f.to_csv(OUT/(name+".csv"),index=False,encoding="utf-8-sig",float_format="%.10g")
    return f
def has(name):return (OUT/(name+".csv")).is_file()
def subset(name,scope,raw):
    if scope in ["archive","library"]:return [(site,h) for site,h in raw.groupby("site",sort=False)]
    return [("all",raw)]
def seed(k):
    return int(hashlib.sha256(k.encode()).hexdigest()[:8],16)
def boots(x,k):
    a=np.asarray(x,float)
    if len(a)<2:return (float(a.mean()),None,None)
    rng=np.random.default_rng(seed(k))
    p=rng.choice(a,(5000,len(a)),replace=True).mean(1)
    return (a.mean(),np.quantile(p,.025),np.quantile(p,.975))
def quality_count(v,scope="primary"):
    return int(v[scope].sum())
def rate(s):
    return np.mean(np.asarray(s,dtype=float))*100.
def score_one(v):
    assert not v["case"].duplicated().any()
    high=np.maximum(v.sqrt,v.linear)
    sites=v.groupby("site")
    r=dict(cases=len(v),sites=v.site.nunique(),mode=v["mode"].iloc[0],pass_all=quality_count(v),area=quality_count(v,"complete"),
       band=quality_count(v,"strict"),legacy=quality_count(v,"legacy"),ground=quality_count(v,"base"),
       box=quality_count(v,"shell_all"),open_graph=len(v)-quality_count(v,"connected"),bad_order=len(v)-quality_count(v,"ordered"),
       robust=int(sites.primary.min().sum()),never=int((~sites.primary.max()).sum()),
       score=rate(v.primary),G=v.G.mean(),D=v.D.mean(),margin=v.margin.mean(),worst=v.margin.min(),
       mean_min_band=v.shaft_min.mean(),pass_devices=int(v.complete_boxes.sum()),boxes=int(v.boxes.sum()),
       pct_six=100.*v.complete_boxes.sum()/v.boxes.sum(),shape_sides=v.sides_pct.mean(),
       stops=int(v.stops.iloc[0]) if v.stops.nunique()==1 else None,stops_min=v.stops.min(),stops_max=v.stops.max(),
       photos=int(v.photos.iloc[0]) if v.photos.nunique()==1 else None,photo_min=v.photos.min(),photo_max=v.photos.max(),
       rings_min=v.turns.min(),rings_max=v.turns.max(),distance=v.length.mean(),max_step=v.max_step.max(),
       q05=v.sqrt.mean(),q1=v.linear.mean(),cost_lo=min(v.sqrt.mean(),v.linear.mean()),cost_hi=max(v.sqrt.mean(),v.linear.mean()),
       worst_cost=high.max(),p95_cost=high.quantile(.95),above85=int(v.over85.sum()),above100=int(v.over100.sum()),
       stress_low=v.stress_lo.mean(),stress_high=v.stress_hi.mean(),stress_peak=v.stress_hi.max(),
       sweep_clearance_proxy=v.sweep_min_radius.min(),min_T=v["T"].min(),max_T=v["T"].max())
    r.update({"bad_"+k:int(((v["G_"+k]<80)|(v["D_"+k]<60)).sum()) for k in ZONES})
    return r
def pair(left,right,signature):
    a=left.set_index("case")
    b=right.set_index("case").loc[a.index]
    assert a.site.equals(b.site) and np.allclose(a["T"],b["T"]) and a.drawseed.equals(b.drawseed)
    x=a.primary;y=b.primary
    rows=[]
    for field in ("primary","legacy","complete"):
        m=a[field];q=b[field]
        delta=100*(m.astype(float)-q.astype(float))
        paired=delta.groupby(a.site).mean()
        pp,lo,hi=boots(paired,signature+field)
        rows.append(dict(metric=field,n=len(a),sites=len(paired),passes=int(m.sum()),baseline_passes=int(q.sum()),
                 kept=int((m&q).sum()),lost=int((~m&q).sum()),gain=int((m&~q).sum()),both_fail=int((~m&~q).sum()),
                 passing_towers=int(m.groupby(a.site).min().sum()),old_towers=int(q.groupby(b.site).min().sum()),
                 share_better=int((paired>0).sum()),share_equal=int((paired==0).sum()),share_worse=int((paired<0).sum()),
                 pp=pp,low95=lo,high95=hi))
    both=x&y
    costs=dict(common=int(both.sum()),common_layouts=int(a.site[both].nunique()),old_passes=int(y.sum()),
           q05_change=(a.sqrt-b.sqrt).mean(),q1_change=(a.linear-b.linear).mean(),
           cheaper_all=int(((a.sqrt<b.sqrt-1.e-9)&(a.linear<b.linear-1.e-9)).sum()),
           cheaper_same=int((both&(a.sqrt<b.sqrt-1.e-9)&(a.linear<b.linear-1.e-9)).sum()))
    for k in ["sqrt","linear"]:
        costs["paired_saving_"+k]=100*(1.-a.loc[both,k].sum()/b.loc[both,k].sum()) if both.any() else None
        costs["saving_"+k]=100.*(1-a[k].sum()/b[k].sum())
    return rows,costs
def compile_scores(prefix=""):
    summaries=[];effects=[];prices=[];bycell=[];regions=[]
    tables=["confirm8","offset8","blind8","frame8","twin8","tall8","original8","perturb8","repeat8","val8","cal8","base8","basecheck8","devblock8","devstudy8","repeatArchive8"]
    for folder in tables:
        name=prefix+folder
        if not has(name+"_cases"):continue
        d=csvread(name+"_cases");scope=d.group.iloc[0]
        if "probes" in d and d.probes.nunique()>1:d=d[d.probes==2048]
        assert all(d.method=="macro") and not d.duplicated(["case","site","plan"]).any()
        if scope not in ("library","archive"):
            truth={q["config"]["id"]:q["config"] for q in read(DATA/(scope+".json"))}
            d["cover"]=d.site.map(lambda key:"all" if truth[key]["canopy"]==truth[key]["cabs"] else ("none" if truth[key]["canopy"]==0 else "some"))
        for part,x in subset(name,scope,d):
            plans=list(x.plan.unique())
            for k,v in x.groupby("plan",sort=False):
                id0=dict(dataset=name,group=scope,part=part,rule=k)
                r=score_one(v);summaries.append(dict(**id0,**r))
                for z in ZONES:
                    g=v["G_"+z];t=v["D_"+z]
                    regions.append(dict(**id0,region=z,n=len(g),G=g.mean(),D=t.mean(),min_g=g.min(),min_d=t.min(),fail_g=(g<80).sum(),fail_d=(t<60).sum(),
                              failed=((g<80)|(t<60)).sum(),p05g=g.quantile(.05),p05d=t.quantile(.05)))
                if scope not in ("library","archive") and name in ["blind8","confirm8","frame8","twin8","tall8","repeat8"]:
                    for field,grouper in (("family",v.type),("delta",v.delta),("shade",v.cover),("height",(v["T"]>=46).map({True:"high",False:"low"}))):
                        for val,w in v.groupby(grouper):
                            sides=np.maximum(w.sqrt,w.linear)
                            bycell.append(dict(**id0,condition=field,value=val,cases=len(w),sites=w.site.nunique(),area=quality_count(w,"complete"),
                                  protected=quality_count(w),ground=quality_count(w,"base"),whole=w.groupby("site").primary.min().sum(),pct=rate(w.primary),
                                  low=min(w.sqrt.mean(),w.linear.mean()),high=max(w.sqrt.mean(),w.linear.mean()),peak=sides.max(),
                                  **{"bad_"+z:((w["G_"+z]<80)|(w["D_"+z]<60)).sum() for z in ZONES}))
                for b in ["MixU","A","R7U","R7K","B8U","Q8U","TiltU","B8K" ,"F8U","F8K","C8U","C8K"]:
                    if b==k or b not in plans:continue
                    if name in ("base8","basecheck8","devblock8","devstudy8","val8","cal8") and b!="MixU":continue
                    pairs,cost=pair(v,x[x.plan==b],name+k+b)
                    effects.extend(dict(**id0,reference=b,**i) for i in pairs)
                    prices.append(dict(**id0,reference=b,**cost))
    record("overview",summaries);record("paired",effects);record("paired_cost",prices)
    record("by_condition",bycell);record("by_zone",regions)
    print("Scores:",len(summaries),len(effects),len(regions),flush=True)
def measurements(groups):
    checks=[];pairs=[];cases=[]
    for name in groups:
        if not has(name+"_measurements"):continue
        df=csvread(name+"_measurements")
        df["station"]=df.site if name=="original8" else "all"
        for cond in ("all","no_fin_matches"):
            d=df[(df.assumption==cond)|(~df.finned)].copy()
            d["err"]=pd.to_numeric(d.dimension_error_mm,errors="coerce")
            d["within50"]=d.err<=50
            d["within10"]=d.err<=10
            assert not d.duplicated(["case","site","rule","unit"]).any()
            for (s,key),r in d.groupby(["station","rule"]):
                for kind,t in [("all",r),*r.groupby("kind")]:
                    rec=dict(dataset=name,part=s,condition=cond,rule=key,kind=kind,n=len(t),recovered=int(t.recovered.sum()),within10=int(t.within10.sum()),
                      within20=int(t.pass20.sum()),within50=int(t.within50.sum()),med=t.err.median(),p90=t.err.quantile(.9),p95=t.err.quantile(.95),
                      rate20=rate(t.pass20),rate50=rate(t.within50),ctr=pd.to_numeric(t.center_mm,errors="coerce").median(),
                      med_xyz=pd.to_numeric(t.point_error_mm,errors="coerce").median(),mean_points=t.n_points.mean(),
                      med_h=pd.to_numeric(t.length_abs_mm,errors="coerce").median(),med_w=pd.to_numeric(t.width_abs_mm,errors="coerce").median(),
                      med_d=pd.to_numeric(t.thickness_abs_mm,errors="coerce").median(),known=rate(t.pass_known_axis))
                    checks.append(rec)
                if name=="original8":continue
                for ckey,t in r.groupby("case"):
                    cases.append(dict(dataset=name,condition=cond,case=ckey,site=t.site.iloc[0],rule=key,n=len(t),med=t.err.median(),
                               rate20=rate(t.pass20),rate50=rate(t.within50)))
                if key=="MixU":continue
                base=d[d.rule=="MixU"]
                p=r.merge(base,on=["case","site","unit"],suffixes=("_x","_base"),validate="1:1")
                assert len(p)==len(base)
                x=p.pass20_x;y=p.pass20_base
                z=100*(x.astype(float)-y.astype(float))
                pp,l,h=boots(z.groupby(p.site).mean(),name+key+cond)
                pairs.append(dict(dataset=name,rule=key,condition=cond,n=len(p),x=int(x.sum()),baseline=int(y.sum()),
                          improved=int((x&~y).sum()),lost=int((~x&y).sum()),pp_by_item=z.mean(),pp_by_site=pp,lo95=l,hi95=h))
    record("size_summary",checks);record("size_by_case",cases);record("size_paired",pairs)
    print("Size summaries:",len(checks))
def readiness():
    s=csvread("overview")
    print(s[(s.dataset.isin(["confirm8","offset8","blind8","frame8","twin8","tall8","original8","perturb8","repeat8"]))&(~s.rule.str.startswith("Pitch"))][
        ["dataset","part","rule","cases","pass_all","ground","legacy","robust","cost_lo","cost_hi","worst_cost"]].round(2).to_string(index=False),flush=True)
if __name__=="__main__":
    compile_scores();measurements(["blind8","original8","confirm8"]);readiness()
