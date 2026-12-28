"""Secondary support stability. Use an identical, denser target union for every old/new nuisance pose of a site.
Each point retains its physical ray to the full mesh. No re-selection. All non-support gates remain untouched."""
from study7 import *
import pandas as pd
from support7 import kind
from surfaces import prepare as sample_surface
def repeat():
    seeds=[80190313,62048012,12381508];base=read(RULES/"freeze8.json")
    menu=[q for q in base["menu"] if q["id"] in ("MixU","R7U","B8U","F8U","B8K","F8K")]
    alt=read(RULES/"perturb8.json")["poses"]
    timing=time.monotonic();out=CACHE/"margin8";out.mkdir(exist_ok=True,parents=True)
    manifest=dict(model=digest(RULES/"freeze8.json"),disturbance=digest(RULES/"perturb8.json"),
        seeds=seeds,n=4096,probes=[2048,4096],plans=[q["id"] for q in menu],interpretation="Post-hoc sensitivity only. Original gates remain the primary results. Sample union held fixed over all camera conditions.")
    specpath=RULES/"margin8.json"
    if specpath.exists():assert read(specpath)==manifest
    else:save(specpath,manifest)
    stats=[]
    for site in ["BlockR","5406"]:
        m=scene("archive",site);tri=geometry(m);draws=[];indexes=[];probes=[]
        for j,seed in enumerate(seeds):
            a=sample_surface(m,[1,1,1,1,4096,1,1],seed,4096,modes=("macro",),tri=tri)
            mask=a["masks"]["macro"]&(a["draw"][3]==4)
            draws.append(tuple(np.ascontiguousarray(v[mask]) for v in a["draw"]))
            probes.append(a["first"][mask]);indexes.extend([j]*mask.sum())
        draw=tuple(np.ascontiguousarray(np.concatenate(v)) for v in zip(*draws))
        ids=np.array(indexes);first=np.concatenate(probes);part=np.array([kind(m,u) for u in draw[4]])
        todo=[q for task in tasks("archive") if task["name"]==site for q in poses_for("archive",m,{},task)]
        todo.extend(q for q in alt if q["block"]==site)
        assert len(todo)==48
        for j,test in enumerate(todo):
            dest=out/(test["case"]+".csv")
            if not dest.exists():
                H,t,seq,s,info,C=prepare7(tri,dict(draw=draw),test,menu);rows0=[]
                for k,key in enumerate(info):
                    G=s[k]>=3;D=s[k]>=4
                    for nprobes in [2048,4096]:
                        live=first<=nprobes
                        g=100*G[live].mean();d=100*D[live].mean()
                        positive=np.array([100*G[live&(ids==v)].mean() for v in range(3)])
                        frames=live&(part=="frames")
                        rows0.append(dict(site=site,case=test["case"],set="original8" if j<12 else "perturb8",rule=key,nprobes=nprobes,n=live.sum(),
                            G=g,D=d,pass_support=bool(g>=80 and d>=60),offset=test["pose"]["offset"],gap=test["pose"]["gap"],
                            delta=test["pose"]["delta"],T=test["pose"]["T"],frames=100*G[frames].mean() if frames.any() else None,
                            r1=positive[0],r2=positive[1],r3=positive[2],lower=positive.min(),upper=positive.max()))
                table(dest,rows0)
            stats.extend(rows(dest))
            if not j%4:print(site,j+1,round(time.monotonic()-timing,1),flush=True)
    table(OUT/"support_dense8.csv",stats)
def report():
    a=pd.read_csv(OUT/"support_dense8.csv");z=[]
    for name in ["original8","perturb8"]:
        b=pd.read_csv(OUT/(name+"_cases.csv"),keep_default_na=False)
        b=b[["site","case","plan","G_support","D_support","primary","primary_reason"]].rename(columns={"plan":"rule"})
        p=a[a["set"]==name].merge(b,on=["site","case","rule"],validate="m:1")
        assert len(p)==(12 if name=="original8" else 36)*2*6*2
        for (site,rule,n),q in p.groupby(["site","rule","nprobes"]):
            ok=q.pass_support;prev=(q.G_support>=80)&(q.D_support>=60)
            other=q.primary_reason.isin(["","support"])
            assert ((other&prev)==q.primary).all()
            h=ok&other
            z.append(dict(dataset=name,part=site,rule=rule,probes=n,poses=len(q),points=q.n.iloc[0],
                  old_full=q.primary.sum(),old_support=prev.sum(),dense_support=ok.sum(),only_support_replaced=h.sum(),
                  changed_to_pass=(h&~q.primary).sum(),changed_to_fail=(~h&q.primary).sum(),mean_G=q.G.mean(),
                  min_G=q.G.min(),p05_G=q.G.quantile(.05),near=((q.G-80).abs()<=.5).sum(),
                  straddles=((q.lower<80)&(q.upper>=80)).sum(),all_three_ok=(q.lower>=80).sum()))
    table(OUT/"support_stability8.csv",z)
    print(pd.DataFrame(z).query("dataset=='perturb8' and probes==2048").round(2).to_string(index=False))
if __name__=="__main__":
    if "--report" not in sys.argv:repeat()
    if (OUT/"perturb8_cases.csv").exists():report()
