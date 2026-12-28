"""Compact, verified point evidence from all 72 R8 pose trials on the two physical-reconstruction derivatives.
Only local sample positions and observations. No raw source mesh or photos are included."""
from observation7 import *
from support7 import kind
import base64
def encode(v):
    return base64.b64encode(np.ascontiguousarray(v).tobytes()).decode("ascii")
def run():
    timing=time.monotonic();poses=read(RULES/"perturb8.json")["poses"]
    target={(q["case"],q["plan"]):q for q in rows(OUT/"perturb8_cases.csv")}
    use=["MixU","R7U","B8U","F8U","B8K","F8K"]
    policy={e["id"]:e for e in read(RULES/"freeze8.json")["menu"]};menu=[policy[k] for k in use]
    db=dict(policies=use,draws={},cases=[],source=digest(OUT/"perturb8_cases.csv"),precision_mm=1,poses="T from mark. Local metric frame. Colors from full-precision rays.")
    check=[]
    for site in ("BlockR","5406"):
        m=scene("archive",site);tri=geometry(m)
        for seed in sorted(set(q["seed"] for q in poses if q["block"]==site)):
            task=dict(name=site,n=3072,seed=seed)
            if not location("archive",task).exists():generate_targets("archive",task,m,tri)
            a=load("archive",task,m)
            face=a["macro"]&(a["first"]>0)&(a["first"]<=2048)
            support=face&(a["z"]==4)
            draw=P,N,f,z,u=tuple(np.ascontiguousarray(a[k][support]) for k in ("P","N","face","z","u"))
            use0=face&(a["z"]!=4)&(a["P"][:,2]>P[:,2].min()-2.)
            context=np.flatnonzero(use0)[::2]
            names,match=np.unique(u,return_inverse=True)
            kinds=[kind(m,i) for i in names];parts=[m["ids"][i] for i in names]
            code=str(seed);lo,hi=float(P[:,2].min()),float(P[:,2].max())
            db["draws"][code]=dict(n=len(P),names=parts,kinds=kinds,indices=encode(match.astype("<u2")),
                      coordinates=encode(np.rint(P*1000).astype("<i4")),zlo=lo,zhi=hi,
                      context=encode(np.rint(a["P"][context]*1000).astype("<i4")))
            for j,trial in enumerate(q for q in poses if q["seed"]==seed):
                H,t,ix,state,spec,C=prepare7(tri,dict(draw=draw),trial,menu)
                free=ignore_framing(*tri,P,N,f,C);assert np.all((H>0)<=free)
                ideal=states6(P,N,z,C,ix,free,Z_MM);assert np.all(ideal>=state)
                item=dict(site=site,case=trial["case"],draw=code,T=trial["pose"]["T"],offset=trial["pose"]["offset"],phase=trial["pose"]["start"],flight=[])
                for i,key in enumerate(use):
                    q=target[trial["case"],key];s=state[i];limit=ideal[i];index=ix[i,ix[i]>=0]
                    views=(H[:,index]>0).sum(1)
                    charge=(s.astype("<u2")+(limit.astype("<u2")<<3)+(views.astype("<u2")<<6)).astype("<u2")
                    assert ((charge&7)==s).all() and (((charge>>3)&7)==limit).all() and ((charge>>6)==views).all()
                    G=float(100*(s>=3).mean());D=float(100*(s==4).mean())
                    assert abs(G-float(q["G_support"]))<1.e-8 and abs(D-float(q["D_support"]))<1.e-8
                    row=dict(code=encode(charge),G=G,D=D,full=q["primary"]=="True",reason=q["primary_reason"],cost=float(q["linear"]),
                             free=float(100*(limit>=3).mean()),stops=len(index))
                    item["flight"].append(row)
                    check.append(dict(site=site,case=trial["case"],rule=key,points=len(s),G=G,D=D,G_ideal=row["free"],
                       no_G=int((s<3).sum()),outside_frame=int(((s<3)&(limit>=3)).sum()),fixed_position_limit=int((limit<3).sum())))
                db["cases"].append(item)
                if j%4==3:print(site,trial["case"],len(P),round(time.monotonic()-timing,1),flush=True)
    assert len(check)==432
    file=DATA/"evidence8.json";file.write_text(json.dumps(db,ensure_ascii=False,separators=(",",":")),encoding="utf8")
    table(OUT/"point_check8.csv",check)
    print("Consistent",len(check),file.stat().st_size)
if __name__=="__main__":run()
