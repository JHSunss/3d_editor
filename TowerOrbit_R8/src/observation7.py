"""Semantic bottleneck audit. Fixed MixU centres: remove only the frame constraint as an upper bound.
Original seven-region outcomes always retain the complete geometry and roof underside."""
from study7 import *
from collections import Counter
import pandas as pd
@njit(cache=True,parallel=True)
def ignore_framing(V,F,h,order,b,P,N,idx,C):
    H=np.zeros((len(P),len(C)),np.uint8)
    for i in prange(len(P)):
        for j in range(len(C)):
            x,y,z,d,co=polar(P[i],N[i],C[j])
            if abs(co)>=.25 and clear_segment(V,F,h,order,b,P[i],C[j],idx[i]):H[i,j]=1
    return H

def part_names(m,P,N,f,z,u):
    kind=np.array(m["kinds"])[u]
    labels=kind.astype("U36")
    awn=kind=="awning"
    top=awn&((f-m["fo"][u])<12)
    labels[awn&~top]="posts"
    labels[top&(N[:,2]<-.999)]="shade_underside"
    labels[top&(N[:,2]>.999)]="shade_upper"
    labels[top&(abs(N[:,2])<=.999)]="shade_edge"
    labels[(kind=="cabinet")&(N[:,2]>.999)]="cabinet_top"
    labels[(kind=="cabinet")&(N[:,2]<-.999)]="cabinet_bottom"
    for s in ["tray","feeder","jumper","crossarm","pole","bracket","radio_plate","collar"]:
        for j in range(4):
            pick=(kind==s)&(np.clip(np.floor(P[:,2]/m["steel"]*4),0,3)==j)
            labels[pick]=s+"_Q"+str(j+1)
    return labels

def audit(group,label,ruleset):
    choice={k["id"]:k for k in ruleset}
    ref={(q["case"],q["plan"]):q for q in rows(OUT/(label+"_cases.csv")) if int(q["probes"])==2048 and q["plan"] in choice}
    input0=entries(group);tick=time.monotonic();parts=[];limits=[];shelter=[]
    jobs=tasks(group)
    for order,job in enumerate(jobs):
        spec=input0[job["name"]];c=spec["config"]
        m=scene(group,job["name"]);a=load(group,job,m)
        tri=None
        live=(a["first"]>0)&(a["first"]<=2048)&a["macro"]
        P,N,f,z,u=(a[k][live] for k in ("P","N","face","z","u"))
        names=part_names(m,P,N,f,z,u)
        cabinet=z==1
        underside=names=="shade_underside"
        sel=int(underside.sum());count=int(cabinet.sum())
        max_roof=float(P[underside,2].max()) if sel else None
        roof_state="none" if c["canopy"]==0 else "all" if c["canopy"]==c["cabs"] else "some"
        shots=poses_for(group,m,spec,job)
        for t in shots:
            for rule in ruleset:
                r=ref[t["case"],rule["id"]]
                key=dict(site=m["id"],case=t["case"],family=c["type"],rule=rule["id"],T=float(r["T"]),delta=t["pose"]["delta"],roofs=roof_state)
                candidate=flights([rule],float(r["T"]),t["H"],t["h"])[0][rule["id"]]
                zmin=float(generate(candidate)[:,2].min())+t["pose"]["T"]+t["pose"]["delta"]
                hidden=bool(sel and zmin>max_roof+.05)
                lostQ=100*sel/count if hidden else 0.
                shade=dict(**key,lowest=zmin,roof_max=max_roof,lower_targets=sel,n=count,all_above=hidden,
                        upper_bound=100-lostQ,pass_cabinet=float(r["G_cabinet"])>=80 and float(r["D_cabinet"])>=60,
                        cabin_G=float(r["G_cabinet"]),cabin_D=float(r["D_cabinet"]),inference_only=False,
                        no_other_deficit=r["primary_reason"]=="cabinet")
                shelter.append(shade)
                for zone in r["failed"].split("|"):
                    if not zone:continue
                    if tri is None:tri=geometry(m)
                    sel0=z==ZONES.index(zone)
                    draw=tuple(np.ascontiguousarray(v[sel0]) for v in (P,N,f,z,u))
                    sample=dict(draw=draw)
                    H,ts,ix,s,d,C=prepare7(tri,sample,t,[rule])
                    free=ignore_framing(*tri,*draw[:3],C)
                    assert np.all((H>0)<=free)
                    sfree=states6(draw[0],draw[1],draw[3],C,ix,free,Z_MM)[0]
                    assert np.all(s[0]<=sfree)
                    g=s[0]>=3;good=s[0]>=4
                    assert abs(100*g.mean()-float(r["G_"+zone]))<1.e-8 and abs(100*good.mean()-float(r["D_"+zone]))<1.e-8
                    part=names[sel0]
                    if zone=="cabinet":
                        cleaned=part!="shade_underside"
                        shade["inference_only"]=bool(g[cleaned].mean()>=.8 and good[cleaned].mean()>=.6)
                        shade["remaining_G"]=100.*g[cleaned].mean()
                        shade["remaining_D"]=100.*good[cleaned].mean()
                    for obj in sorted(set(part)):
                        q=part==obj
                        parts.append(dict(**key,zone=zone,part=obj,points=q.sum(),G=(q&g).sum(),D=(q&good).sum(),miss=(q&~g).sum(),
                              no_view=(q&(s[0]==1)).sum(),Gfree=(q&(sfree>=3)).sum(),Dfree=(q&(sfree>=4)).sum()))
                    limits.append(dict(**key,zone=zone,G0=100*g.mean(),D0=100*good.mean(),Gfree=100*np.mean(sfree>=3),
                                Dfree=100*np.mean(sfree>=4),possible=bool(np.mean(sfree>=3)>=.8 and np.mean(sfree>=4)>=.6),
                                missed=int((~g).sum()),without_view=int((s[0]==1).sum())))
        if (order+1)%5==0:print(group,order+1,len(jobs),round(time.monotonic()-tick,2),flush=True)
        del m,a,tri
    table(OUT/(label+"_limits.csv"),limits)
    table(OUT/(label+"_parts.csv"),parts)
    table(OUT/(label+"_roof.csv"),shelter)
    df=pd.DataFrame(limits);pc=pd.DataFrame(parts);roof=pd.DataFrame(shelter)
    print(df.groupby(["rule","zone"])[["G0","D0","Gfree","Dfree","possible"]].agg({"G0":"mean","D0":"mean","Gfree":"mean","Dfree":"mean","possible":["sum","size"]}).round(2).to_string())
    print(roof.groupby(["rule","roofs"])["pass_cabinet"].agg(["sum","size"]).to_string())
    print(pc[pc.zone=="cabinet"].groupby(["rule","part"]).miss.sum().to_string())
if __name__=="__main__":
    audit("retest","controls",[old("MixU")])
