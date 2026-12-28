"""Post-test diagnostic for the sole MixU to C8U lost pose in confirmation.
One fixed geometry and camera set, repeated surface quadrature. No changes to original pass/fail tables."""
from observation7 import *
from surfaces import prepare
import pandas as pd
def run():
    ref=pd.read_csv(OUT/"confirm8_cases.csv");base=ref[ref.plan=="MixU"].set_index("case");new=ref[ref.plan=="C8U"].set_index("case").loc[base.index]
    failure=base[base.primary&~new.primary];assert list(failure.index)==["N8-A4-02-3"]
    site=failure.iloc[0].site;spec=entries("confirm8")[site];m=scene("confirm8",site);tri=geometry(m)
    case=poses_for("confirm8",m,spec,dict(name=site))[2];assert case["case"]==failure.index[0]
    rules=[p for p in read(RULES/"follow8.json")["menu"] if p["id"] in ["MixU","B8U","C8U","R7U","F8K"]]
    seedlist=[84190241+1013*i for i in range(12)]
    info=dict(scope="Same pose and model. Twelve independently jittered stratified draws of 8192 cabinet samples. Nested 2048 and 4096 probe estimates. No changes to main verdict.",case=case,seeds=seedlist,plans=[p["id"] for p in rules])
    path=RULES/"cabinet8.json"
    if path.exists():assert read(path)==info
    else:save(path,info)
    data=[];tick=time.monotonic()
    for i,seed in enumerate(seedlist):
        a=prepare(m,[1,8192,1,1,1,1,1],seed,4096,modes=("macro",),tri=tri)
        good=a["masks"]["macro"]&(a["draw"][3]==1)
        draw=P,N,f,z,u=tuple(np.ascontiguousarray(v[good]) for v in a["draw"])
        part=part_names(m,P,N,f,z,u);under=part=="shade_underside"
        H,t,seq,st,specs,C=prepare7(tri,dict(draw=draw),case,rules)
        for probes in [2048,4096]:
            idx=a["first"][good]<=probes
            ix=list(specs).index("MixU");baseline=st[ix]>=3
            for j,key in enumerate(specs):
                g=st[j]>=3;d=st[j]>=4
                data.append(dict(site=site,case=case["case"],plan=key,seed=seed,probes=probes,n=idx.sum(),nG=(g&idx).sum(),nD=(d&idx).sum(),
                    cabinet_pass=g[idx].mean()>=.80 and d[idx].mean()>=.60,G=100*g[idx].mean(),D=100*d[idx].mean(),
                    shade_under=(under&idx).sum(),under_supported=(under&g&idx).sum(),other_miss=(idx&~under&~g).sum(),
                    added=(idx&g&~baseline).sum(),lost=(idx&~g&baseline).sum()))
        print("cabinet",i+1,len(P),round(time.monotonic()-tick,2),flush=True)
    tab=pd.DataFrame(data);assert len(tab)==120
    table(OUT/"cabinet_redraw8.csv",data);out=[]
    for (key,probes),q in tab.groupby(["plan","probes"]):
        out.append(dict(rule=key,probes=probes,draws=len(q),passed=q.cabinet_pass.sum(),points=q.n.sum(),pooled=100*q.nG.sum()/q.n.sum(),
            min_G=q.G.min(),max_G=q.G.max(),sd=q.G.std(),net_vs_mix=100*(q.added.sum()-q.lost.sum())/q.n.sum(),
            shade_points=q.shade_under.sum(),shade_ok=q.under_supported.sum(),no_shade_diagnostic=100*(q.nG.sum()-q.under_supported.sum())/(q.n.sum()-q.shade_under.sum())))
    table(OUT/"cabinet_stability8.csv",out)
    print(pd.DataFrame(out).round(3).to_string(index=False))
if __name__=="__main__":run()
