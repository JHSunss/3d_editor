"""Cross-check study summaries and identify proximate bottlenecks without changing eligibility."""
from report7 import *
def diagnosis():
    r=[];c=[];trials=[]
    for label in ["controls","first"]:
        diag=csvread(label+"_limits");parts=csvread(label+"_parts")
        roof=csvread(label+"_roof")
        for rule,data in roof.groupby("rule"):
            bad=data[~data.pass_cabinet]
            upper=diag[(diag.rule==rule)&(diag.zone=="cabinet")]
            assert len(upper)==len(bad)
            r.append(dict(dataset=label,rule=rule,n=len(bad),free=upper.possible.sum(),clean=bad.inference_only.sum(),solo=bad.no_other_deficit.sum(),
                all_above=bad.all_above.sum(),mean_G=bad.cabin_G.mean(),shade_drop=parts[(parts.rule==rule)&(parts.part=="shade_underside")].miss.sum()/
                  parts[(parts.rule==rule)&(parts.zone=="cabinet")].miss.sum()*100))
        for (rule,region),d in diag.groupby(["rule","zone"]):
            s=parts[(parts.rule==rule)&(parts.zone==region)].groupby("part").sum(numeric_only=True)
            assert d.missed.sum()==s.miss.sum()
            assert (d.Gfree+1e-8>=d.G0).all() and (d.Dfree+1e-8>=d.D0).all()
            for piece,t in s.sort_values("miss",ascending=False).iterrows():
                c.append(dict(dataset=label,rule=rule,zone=region,part=piece,n=len(d),free=d.possible.sum(),G=d.G0.mean(),D=d.D0.mean(),
                Gfree=d.Gfree.mean(),Dfree=d.Dfree.mean(),missing=t.miss,part_contribution=t.miss/s.miss.sum()*100,
                recoverable=t.Gfree-t.G,irreducible=t.points-t.Gfree))
    record("attribution",c)
    print(record("roof_details",r).round(2).to_string(index=False))
    for label in ["first","mechanisms","high","back","reference","redraw"]:
        if not has(label+"_cases"):continue
        d=csvread(label+"_cases");d=d[d.probes==2048]
        for k,r in d.groupby("plan"):
            if k not in ["A","MixU","R7U","R7K","N72","F56U","F64U","F72U","Swap10","DropOnly","Level"]:continue
            for site,g in r.groupby("site"):
                trials.append(dict(dataset=label,rule=k,site=site,geometry=g.type.iloc[0],cases=len(g),passed=g.primary.sum(),lower=g.margin.min(),
                  upper=g.margin.max(),Gsupport=g.G_support.min(),Dsupport=g.D_support.min(),lower_cost=g.sqrt.mean(),upper_cost=g.linear.mean(),
                  failures=" | ".join(sorted(set(x for x in g.primary_reason if x)))))
    record("repeats",trials)
def motion():
    r=csvread("first_motion_summary")
    out=[]
    for cond,g in r.groupby("scenario"):
        d=g.set_index("plan")
        for k in ("MixU","Swap10","R7U","R7K","F72U","F64U","F56U"):
            x=d.loc[k]
            out.append(dict(model=cond,rule=k,scheduled=x.scheduled,alternating=x.alternating,optimized=x.optimized,dp_saving=x.scheduled-x.optimized,
                     avg_flips=x.flips,dp_peak=x.worst,extra_time=x.extra_time,
                     pct_vs_mix=100*(1-x.scheduled/d.loc["MixU"].scheduled),pct_dp_vs_mix=100*(1-x.optimized/d.loc["MixU"].optimized)))
    record("motion_trade",out)
def main():
    diagnosis();motion()
if __name__=="__main__":main()
