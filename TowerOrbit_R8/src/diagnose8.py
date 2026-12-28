"""Post-lock sensitivity checks, ground ablation, paired frame effects and margins."""
from report8 import *
from stability7 import burden,threshold
from pathlib import Path
def macros():
    plans={q["id"]:q for q in read(RULES/"bottom8.json")["menu"]}
    data=[]
    for group in ["base8","basecheck8"]:
        d=csvread(group+"_cases")
        for k,x in d.groupby("plan"):
            b=plans[k].get("rings7",[{}])[-1]
            x=x.copy();x["angle"]=b.get("p",-28.);x["height"]=b.get("z",7.5)
            data.append(x)
    d=pd.concat(data);index="case"
    base=d[d.plan=="R7U"].set_index(index)
    out=[]
    for key,y in d.groupby("plan"):
        a=y.set_index(index).loc[base.index];q=a.primary;b=base.primary
        out.append(dict(rule=key,height=a.height.iloc[0],pitch=a.angle.iloc[0],n=len(a),hits=q.sum(),ground=a.base.sum(),
            new=(q&~b).sum(),lost=(b&~q).sum(),cab=((a.G_cabinet<80)|(a.D_cabinet<60)).sum(),
            cable=((a.G_cable<80)|(a.D_cable<60)).sum(),shaft=((a.G_shaft<80)|(a.D_shaft<60)).sum(),
            device=((a.G_device<80)|(a.D_device<60)).sum(),support=((a.G_support<80)|(a.D_support<60)).sum(),
            avg=a.linear.mean(),mean_G_ground=a.G_ground.mean(),mean_G_cab=a.G_cabinet.mean()))
    record("bottom8_summary",out)
def frame():
    if not has("twin8_cases") or not has("frame8_cases"):return
    a=csvread("frame8_cases");b=csvread("twin8_cases")
    first=read(DATA/"frame8.json");second=read(DATA/"twin8.json")
    labels={}
    for x,y in zip(first,second):
        labels[x["config"]["id"]]=x["config"].pop("frame8");assert x==y
    k=["site","case","plan"]
    r=a.merge(b,on=k,suffixes=("","_b"),validate="1:1")
    assert len(r)==len(a)==len(b)
    for name in ("T","delta","drawseed","stops","photos","sqrt","linear","length"):assert np.allclose(r[name],r[name+"_b"])
    r["kit"]=r.site.map(labels);out=[];shift=[]
    for code,g in r.groupby("plan"):
        for kind,p in [("all",g),*g.groupby("kit")]:
            q=p.primary;b0=p.primary_b;pp,lo,hi=boots(100.*(q.astype(float)-b0.astype(float)).groupby(p.site).mean(),code+kind)
            out.append(dict(rule=code,kit=kind,n=len(p),sites=p.site.nunique(),plain=b0.sum(),hard=q.sum(),new=(q&~b0).sum(),lost=(b0&~q).sum(),
                 delta=pp,ci_lo=lo,ci_hi=hi,delta_support=(p.G_support-p.G_support_b).mean(),delta_device=(p.G_device-p.G_device_b).mean(),
                 delta_cable=(p.D_cable-p.D_cable_b).mean(),side_losses=(p.shell_all_b&~p.shell_all).sum(),max_energy_gap=abs(p.linear-p.linear_b).max()))
        for _,u in g.iterrows():
            shift.append(dict(site=u.site,kit=u.kit,case=u["case"],rule=code,plain=bool(u.primary_b),hard=bool(u.primary),
                old_reason=u.primary_reason_b,new_reason=u.primary_reason,d_support=u.G_support-u.G_support_b,
                d_device=u.G_device-u.G_device_b,d_cable=u.D_cable-u.D_cable_b))
    record("frame_effect8",out);record("frame_shift8",shift)
def sampling():
    if not has("repeat8_cases"):return
    d=csvread("blind8_cases");f=csvread("repeat8_cases");out=[]
    for (key,pr),q in f.groupby(["plan","probes"]):
        g=d[d.plan==key].set_index("case").loc[q.case]
        a=g.primary.values;b=q.primary.values
        assert np.allclose(g.sqrt,q.sqrt) and np.array_equal(q.shell_all,g.shell_all)
        out.append(dict(rule=key,probes=pr,sites=q.site.nunique(),n=len(q),before=a.sum(),after=b.sum(),new=(b&~a).sum(),lost=(a&~b).sum(),consistency=(b==a).mean()*100,
                median_G=abs(q.G.values-g.G.values).mean(),p95_support=np.quantile(abs(q.G_support.values-g.G_support.values),.95)))
    record("sampling8",out)
def detail():
    stat=[];branches=[];bad=[];groups=["confirm8","offset8","blind8","frame8","tall8","twin8","original8","perturb8"]
    for name in groups:
        if not has(name+"_cases"):continue
        t=csvread(name+"_cases")
        for part,v in subset(name,t.group.iloc[0],t):
            for key,w in v.groupby("plan"):
                for control in ("A","MixU","R7U","R7K","TiltU","B8U","Q8U","F8U","C8U"):
                    if key==control or control not in v.plan.unique():continue
                    u=w.set_index("case");b=v[v.plan==control].set_index("case").loc[u.index]
                    for case,r in u[b.primary&~u.primary].iterrows():
                        bad.append(dict(dataset=name,part=part,site=r.site,case=case,rule=key,control=control,reason=r.primary_reason,
                          margin=r.margin,old_margin=b.loc[case].margin,shaft_min=r.shaft_min,prior_band=b.loc[case].shaft_min,
                          missing_boxes=r.incomplete_boxes,offset_ground=r.delta,T=r["T"]))
                for a,b in w.groupby("turns"):
                    branches.append(dict(dataset=name,part=part,rule=key,turns=a,n=len(b),minT=b["T"].min(),maxT=b["T"].max(),
                      strict=b.primary.sum(),ground=b.base.sum(),mean=b.linear.mean(),lower=b.sqrt.mean(),peak=np.maximum(b.linear,b.sqrt).max(),above85=b.over85.sum(),
                      nlow=b.stops.min(),nhigh=b.stops.max(),plow=b.photos.min(),phigh=b.photos.max(),distance=b.length.mean()))
                if name!="perturb8":continue
                for kind in ["offset","gap","delta","hError_m","steelError_m"]:
                    for k,x in w.groupby(kind):
                        stat.append(dict(site=part,rule=key,factor=kind,value=k,n=len(x),passed=x.primary.sum(),supports=(x.G_support<80).sum(),
                            minimum=x.G_support.min(),G_support=x.G_support.mean(),D_support=x.D_support.mean(),base=x.base.sum(),shell=x.shell_all.sum(),
                            scheduled=x.linear.mean()))
    record("branches8",branches);record("adverse8",bad);record("shifts8",stat)
def run():
    macros();frame();sampling();detail()
    if has("blind8_movement") and has("blind8_cases"):burden("blind8")
    if has("confirm8_movement") and has("confirm8_cases"):burden("confirm8","confirm_")
    threshold(["confirm8","offset8","blind8","frame8","twin8","tall8","original8","perturb8","repeat8"])
if __name__=="__main__":run()
