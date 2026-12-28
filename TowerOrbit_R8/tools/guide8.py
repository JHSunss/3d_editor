"""Simulation recipe explorer, local metric positions only. No device connection, geographic commands or autonomous flight."""
from pathlib import Path
import sys,argparse,json,itertools
P=Path(__file__).resolve().parents[1];sys.path.insert(0,str(P/"src"))
from study7 import *
from report8 import csvread,record,boots
import pandas as pd
def cases(T,k="C8U",H=None,h=None):
    assert 24.5<=T<=70.0,"Please use a simulated T between 24.5 and 70 m."
    bank={q["id"]:q for q in read(RULES/"follow8.json")["menu"]};q=bank[k]
    if q["mode"]=="K":assert H is not None and h is not None and 2<=h<=H,"Supply --steel and --hang for the known-height branch."
    v=flights([q],T,H,h)[1][k];route=v["route"];info=v["info"];t=generate(route)
    assert v["ordered"]
    summary=dict(T=T,plan=k,mode=q["mode"],turns=len(route.turns),stops=route.count,photos=route.photos,length_m=info["length"],
      model_sqrt=info["root_pct"],model_linear=info["linear_pct"],max_nominal=info["cost"])
    ledger=[];a=0
    for i,n in enumerate(getattr(route,"counts",[route.n]*len(route.turns))):
        pts=t[a:a+n,:];a+=n
        z=pts[:,2]+T;two=pts[:,3]!=pts[:,4]
        ledger.append(dict(plan=k,T=T,steel=H,hang=h,turn=i+1,n=n,photos=n+int(two.sum()),phase_deg=float(np.rad2deg(pts[0,0])),
               step_deg=360./n,r_first_m=pts[0,1],r_last_m=pts[-1,1],z_first_takeoff_m=z[0],z_last_takeoff_m=z[-1],
               first_pitch_deg=pts[0,3],second_pitch_deg=pts[0,4] if two[0] else "",double=int(two.sum())))
    assert sum(x["photos"] for x in ledger)==summary["photos"]
    return summary,ledger
def export():
    book=[];rules0=[]
    for T in sorted(set([24.6,33.7,35.7,43.9,44.,44.1,45.2]+list(range(25,71)))):
        for k in ("C8U","B8U","F8U","R7U","MixU"):
            table0,turns=cases(float(T),k)
            book.append(table0);rules0.extend(turns)
    table(OUT/"guide8.csv",book);table(OUT/"turns8.csv",rules0)
    sensitivity=[];uncertainty=[]
    for label in ("blind8","confirm8"):
        df=csvread(label+"_cases")
        for name,x in df.groupby("plan"):
            ref=df[df.plan=="MixU"].set_index("case").loc[x.case]
            for model in ["sqrt","linear"]:
                avg,l,h=boots(x[model].groupby(x.site).mean(),label+name+model)
                diff=ref[model].values-x[model].values
                m,a,b=boots(pd.Series(diff).groupby(x.site.values).mean(),label+name+model+"delta")
                uncertainty.append(dict(dataset=label,plan=name,model=model,energy=avg,lo95=l,hi95=h,delta_from_mix_pp=m,low_delta_pp=a,high_delta_pp=b))
    trial=csvread("confirm8_cases")
    for k in ("C8U","B8U","C8K","B8K"):
        x=trial[trial.plan==k];low=x[x.turns==4];high=x[x.turns==3]
        for frac in np.arange(101)/100.:
            pair=[a*frac+(1.-frac)*b for a,b in [(low.sqrt.mean(),high.sqrt.mean()),(low.linear.mean(),high.linear.mean())]]
            sensitivity.append(dict(rule=k,low_share=frac,model_sqrt=pair[0],model_linear=pair[1],reduction_low=100-max(pair),reduction_high=100-min(pair),
                       under85=bool(max(pair)<=85.)))
    record("fleet8",sensitivity);record("energy_clusters8",uncertainty)
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--mark",type=float);ap.add_argument("--plan",default="C8U");ap.add_argument("--steel",type=float);ap.add_argument("--hang",type=float)
    args=ap.parse_args()
    if args.mark is None:export()
    else:
        overview,route=cases(args.mark,args.plan,args.steel,args.hang)
        print(json.dumps(dict(assumption="Simulation only, after marking and until last exposure.",summary=overview,rings=route),ensure_ascii=False,indent=2,default=lambda v:v.item()))
