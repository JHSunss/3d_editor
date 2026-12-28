"""Information-value stress, not a new selected flight. R8's T>=44 m branch only.
At fixed pose and fixed target draw, vary only H and h. Keep the exact primary criterion including all hardware."""
from study7 import *
import pandas as pd
from report8 import record,boots
def evaluate(inputs,test,scene0,tri,base):
    q=test["pose"];t=q["T"];assert t>=44
    candidates={};spec={};factors={}
    H=scene0["steel"];h=scene0["center"]
    for label,sign,source in [("T_only",0,"U"),("with_prior",0,"K"),("true_mean",0,"E"),
                               ("minus4",-1,"E"),("minus2",-.5,"E"),("plus2",.5,"E"),("plus4",1.,"E")]:
        if source=="U":row=inputs[0];HH=test["H"];hh=test["h"]
        elif source=="K":row=inputs[1];HH=test["H"];hh=test["h"]
        else:row=inputs[1];HH=H+sign;hh=min(HH,h-3.*sign)
        opt=dict(row,id=label)
        cr,details=flights([opt],t,HH,hh);candidates.update(cr);spec.update(details)
        factors[label]=dict(height_obs=HH,hang_obs=hh,truth_H=H,truth_h=h,gap_error=(HH-hh)-(H-h) if source!="U" else "",
                       requested=4*sign if source=="E" else "")
    coord=np.array([q["offset"]*math.cos(math.radians(q["bearing"])),q["offset"]*math.sin(math.radians(q["bearing"])),q["T"]+q["delta"]])
    C,ix,H0,s=intersect7(tri,base["draw"],coord,q["start"],q["pitchErr"],candidates)
    P,N,face,z,u=base["draw"]
    st=states6(P,N,z,C,ix,H0,Z_MM)
    return (H0,s,ix,st,spec,C),factors
def run(group):
    name="B8" if group=="blind8" else "C8"
    book=read(RULES/("freeze8.json" if group=="blind8" else "follow8.json"))
    plan={v["id"]:v for v in book["menu"]};inputs=[plan[name+"U"],plan[name+"K"]]
    archive={(r["case"],r["plan"]):r for r in rows(OUT/(group+"_cases.csv")) if r["plan"] in {name+"U",name+"K"}}
    for (case,key),r in archive.items():
        if float(r["T"])>=44:continue
        u,k=(archive[case,name+i] for i in "UK")
        assert all(u[h]==k[h] for h in ("sqrt","linear","primary","G","D","D_support","D_device"))
    specs=entries(group);g=CACHE/"prior8"/group;g.mkdir(exist_ok=True,parents=True);all0=[];tick=time.monotonic()
    for i,task in enumerate(tasks(group)):
        key=task["name"];sp=specs[key]
        chosen=[a for a in range(3) if float(archive[key+"-"+str(a+1),name+"U"]["T"])>=44]
        if not chosen:continue
        local=g/(key+".csv")
        if not local.exists():
            m=scene(group,key);tri=geometry(m);base=panels(group,task,m,tri,2048,True);trial=[]
            for j,t in enumerate(poses_for(group,m,sp,task)):
                if j not in chosen:continue
                data,fac=evaluate(inputs,t,m,tri,base)
                lines,_,_=results7(group,m,t,base,data,False,False)
                for r in lines:
                    label=r["plan"]
                    if label in ("T_only","with_prior"):
                        a=archive[t["case"],name+("U" if label=="T_only" else "K")]
                        for field in ["sqrt","linear","G","D","shaft_min"]+["G_"+z for z in ZONES]+["D_"+z for z in ZONES]:
                            assert abs(float(a[field])-r[field])<1.e-8,(key,field)
                        assert (a["primary"]=="True")==r["primary"]
                    trial.append(dict(**r,**fac[label]))
                del data
            del m,tri,base
            table(local,trial)
        all0.extend(rows(local))
        print(group,i+1,key,len(all0),round(time.monotonic()-tick,1),flush=True)
    table(OUT/(group+"_prior_stress.csv"),all0)
def report():
    out=[];low=[];losses=[]
    for group in ("blind8","confirm8"):
        p=OUT/(group+"_prior_stress.csv")
        if not p.exists():continue
        test=pd.read_csv(p,keep_default_na=False)
        cases=test.pivot(index="case",columns="plan",values="primary")
        assert len(cases)==(170 if group=="blind8" else 140) and len(test)==7*len(cases)
        base=cases.T_only;prior=cases.with_prior
        for k,s in test.groupby("plan",sort=False):
            v=cases[k];u=s.set_index("case").loc[cases.index]
            pp,a,b=boots(100*(v.astype(float)-base.astype(float)).groupby(u.site).mean(),group+k)
            out.append(dict(dataset=group,rule=k,n=len(v),sites=u.site.nunique(),passed=v.sum(),new=(v&~base).sum(),lost=(base&~v).sum(),
              paired_pp=pp,low95=a,high95=b,lost_vs_prior=(~v&prior).sum(),energy=u.linear.mean(),min_support=u.G_support.min(),support_bad=(u.G_support<80).sum(),
              cable_bad=((u.G_cable<80)|(u.D_cable<60)).sum(),shaft_bad=((u.G_shaft<80)|(u.D_shaft<60)).sum(),
              p05=u.margin.quantile(.05),mean_gap_error=pd.to_numeric(u.gap_error,errors="coerce").mean()))
        robust=cases[["minus4","minus2","true_mean","plus2","plus4"]]
        unanimous=robust.all(axis=1);sensitive=robust.any(axis=1)&~unanimous
        low.append(dict(dataset=group,n=len(base),stable=unanimous.sum(),never=(~robust.any(axis=1)).sum(),uncertain=sensitive.sum(),base_ok_at_risk=(sensitive&base).sum(),
                  base_lost_at_least_once=(base&~unanimous).sum(),all_improve=(~base&unanimous).sum()))
        for k,x in cases[sensitive].iterrows():losses.append(dict(dataset=group,case=k,**x.to_dict()))
    t=record("prior_effect8",out);record("prior_sensitivity8",low);record("prior_switches8",losses)
    print(t.round(2).to_string(index=False))
if __name__=="__main__":
    if "--report" not in sys.argv:
        run("confirm8");run("blind8")
    report()
