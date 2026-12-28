"""Regular cyclic exposure order. Calibrate on validation poses; hold geometry, both exposures and energy parameters fixed.
The minimax pick is secondary to the registered nominal energy. No assumed field calibration."""
from economics7 import *
import itertools,datetime
@njit(cache=True)
def permutations8(t,travel,overlap,up,down,reset):
    out=np.zeros(16)
    for j in range(16):
        prev=0.;cost=0.;ix=0
        for i in range(len(t)):
            dual=t[i,3]!=t[i,4]
            flip=(j>>(ix%4))&1 if dual else 0
            a,b=t[i,3+flip],t[i,4-flip]
            if i and reset:cost+=max(0.,join_time(prev,a,up,down)-overlap*travel[i])
            if dual:cost+=up if b>a else down
            ix+=int(dual);prev=b
        assert ix in (20,28)
        out[j]=cost
    return out
def label(j):return "".join("U" if (j>>i)&1 else "D" for i in range(4))
def profile8(group):
    lock=read(RULES/"freeze8.json")
    controls={name:scores(A,m)["down"] for name,m in SCENARIOS.items()}
    menu=[p for p in lock["menu"] if p["id"] in ["B8U","B8K"]]
    logs=[]
    for v in entries(group).values():
        c=v["config"]
        for j,pose in enumerate(v["poses"]):
            T=c["H"]+c["tip"]+pose["gap"]-pose["delta"]
            routes,_=flights(menu,T,**v["prior"])
            for k,plan in routes.items():
                t,vec,legs=mechanics(plan)
                for name,q in SCENARIOS.items():
                    m,time_,b=movement(t,vec,legs,q)
                    args=(t,time_,q.get("overlap",1.),q.get("up",3.6),q.get("down",2.2),q.get("reset",False))
                    cyc=100*(m+permutations8(*args))/controls[name]
                    ideal=100*(m+schedule(*args,2)[0])/controls[name]
                    assert min(cyc)>=ideal-1.e-9
                    assert abs(cyc[0]-100*(m+schedule(*args,0)[0])/controls[name])<1.e-8
                    assert abs(cyc[10]-100*(m+schedule(*args,1)[0])/controls[name])<1.e-8
                    logs.append(dict(group=group,site=c["id"],case=c["id"]+"-"+str(j+1),T=T,plan=k,scenario=name,ideal=ideal,
                        **{label(q):v for q,v in enumerate(cyc)}))
    return pd.DataFrame(logs)
def rank(d):
    mean=d.groupby(["plan","scenario"])[["ideal"]+[label(q) for q in range(16)]].mean()
    a=[]
    for policy in ["B8U","B8K","pooled"]:
        u=mean if policy=="pooled" else mean.loc[[policy]]
        for n in range(16):
            v=u[label(n)];diff=v-u.ideal
            a.append(dict(target=policy,sequence=label(n),worst=v.max(),gap=diff.max(),mean_gap=diff.mean(),typical=v.mean(),worst_at=v.idxmax()[1]))
    return pd.DataFrame(a).sort_values(["target","worst","gap","mean_gap","sequence"])
def run():
    cal=profile8("validate8")
    t=rank(cal);q=t[t.target=="pooled"].iloc[0]
    chosen=q.sequence;f=RULES/"sequence8.json"
    v=dict(criterion="Post-lock operational sensitivity. Single regular four-step pattern minimizes the largest scenario mean over U and K on 30 validation sites. Then lowest worst and average DP regrets. No B8U/B8K changes. D shallow first. U steep first.",pattern=chosen,
      validation=digest(DATA/"validate8.json"),flight=digest(RULES/"freeze8.json"),motion=digest(ROOT/"src/economics7.py"))
    if f.exists():assert read(f)==v
    else:save(f,v)
    t.to_csv(OUT/"sequence8_calibration.csv",index=False,encoding="utf-8-sig")
    d=profile8("blind8");rows0=[]
    for (k,m),x in d.groupby(["plan","scenario"]):
        rows0.append(dict(plan=k,scenario=m,pattern=chosen,original=x.DDDD.mean(),alternate=x.DUDU.mean(),reverse_start=x.UDUD.mean(),
              fixed=x[chosen].mean(),ideal=x.ideal.mean(),peak=x[chosen].max(),above85=(x[chosen]>85.).sum(),
              above100=(x[chosen]>100.).sum(),regret=x[chosen].mean()-x.ideal.mean(),saved=x.DDDD.mean()-x[chosen].mean()))
    table(OUT/"sequence8.csv",rows0)
    d.to_csv(OUT/"sequence8_detail.csv",index=False,encoding="utf-8-sig",float_format="%.10g")
    print(pd.DataFrame(rows0).query("plan=='B8U'").round(2).to_string(index=False))
if __name__=="__main__":run()
