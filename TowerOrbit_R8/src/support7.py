"""Audit which pieces of the existing support assemblies are lost by R7, holding all surface identities fixed."""
from observation7 import *
def kind(m,i):
    v=m["ids"][i]
    if m["id"]=="BlockR":
        if v.startswith("PLUG"):return "ports"
        if v.startswith("CL-"):return "brackets"
        if v.startswith("MW-CAN"):return "dish_back"
        if m["kinds"][i]=="posts":return "poles"
        if v.startswith("ARM"):return "lower_arms"
        return "frames"
    return m["kinds"][i]
def run():
    policy=read(RULES/"freeze7.json")["menu"]
    candidates=[v for v in policy if v["id"] in ("R7U","R7K","MixU","Plus10","Swap10","F72U")]
    original={}
    if (OUT/"reference_cases.csv").exists():
        original={(x["site"],x["case"],x["plan"]):x for x in rows(OUT/"reference_cases.csv")}
    records=[];pieces=[];overall=[];old=None;tic=time.monotonic()
    for task in tasks("archive"):
        if old!=task["name"]:
            if old is not None:del m,tri
            old=task["name"];m=scene("archive",old);tri=geometry(m)
        a=load("archive",task,m)
        live=a["macro"]&(a["first"]>0)&(a["first"]<=2048)&(a["z"]==4)
        draw=P,N,f,z,u=tuple(a[k][live] for k in ("P","N","face","z","u"))
        names=np.array([kind(m,i) for i in u])
        for test in poses_for("archive",m,{},task):
            H,t,ix,st,spec,C=prepare7(tri,dict(draw=draw),test,candidates)
            unlimited=ignore_framing(*tri,P,N,f,C)
            assert np.all(unlimited>=(H>0))
            bounds=states6(P,N,z,C,ix,unlimited,Z_MM)
            current=(st[list(spec).index("MixU")]>=3)
            for i,plan0 in enumerate(spec):
                g=st[i]>=3;d=st[i]>=4
                seen=(st[i]>1)
                ideal=bounds[i]>=3
                if original:
                    archived=original[old,test["id"] if "id" in test else test["case"],plan0]
                    assert abs(g.mean()*100-float(archived["G_support"]))<1e-8
                a0=dict(site=old,case=test["case"],rule=plan0,seed=task["seed"])
                overall.append(dict(**a0,n=len(P),G=100*g.mean(),D=100*d.mean(),free=100*ideal.mean(),missing=(~g).sum(),
                    no_view=(~seen).sum(),FOV_loss=(ideal&~g).sum(),geometric_loss=(~ideal).sum(),lost=(current&~g).sum(),won=(~current&g).sum()))
                for k in sorted(set(names)):
                    sel=names==k
                    records.append(dict(**a0,part=k,points=sel.sum(),G=(g&sel).sum(),D=(d&sel).sum(),any=(seen&sel).sum(),ideal=(ideal&sel).sum(),
                       missing=(~g&sel).sum(),lost=(current&~g&sel).sum(),won=(~current&g&sel).sum()))
                for k in np.unique(u):
                    sel=u==k
                    pieces.append(dict(**a0,unit=m["ids"][k],part=kind(m,k),points=sel.sum(),G=int(g[sel].sum()),
                      D=int(d[sel].sum()),z=P[sel,2].mean(),lost=(current&~g&sel).sum(),won=(~current&g&sel).sum()))
        print(old,task["seed"],len(P),round(time.monotonic()-tic,1),flush=True)
    table(OUT/"support_by_part.csv",records);table(OUT/"support_matching.csv",overall);table(OUT/"support_by_item.csv",pieces)
    result=[]
    df=pd.DataFrame(records)
    for (site,rule),q in df.groupby(["site","rule"]):
        for part,v in q.groupby("part"):
            n=v.points.sum()
            result.append(dict(site=site,rule=rule,part=part,points=n,share=100*n/q.points.sum(),G=100*v.G.sum()/n,D=100*v.D.sum()/n,
                      ideal=100*v.ideal.sum()/n,missing=v.missing.sum(),losses=v.lost.sum(),gains=v.won.sum(),
                      miss_pct=100*v.missing.sum()/q.missing.sum(),net_pp=100.*(v.won.sum()-v.lost.sum())/q.points.sum()))
    table(OUT/"support_summary.csv",result)
    print(pd.DataFrame(result).query("site=='BlockR' and rule=='R7U'").round(2).to_string(index=False),flush=True)
if __name__=="__main__":run()
