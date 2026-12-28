"""Layered, stop-and-shoot, variable-height sweeps. New hypotheses from development T series.
No target-by-target position choice. Optional 'replace' and 'every' apply around a complete sweep."""
from menu7 import *
def planlist():
    p0=read(R7/"variants.json")["menu"]
    parent={v["id"]:v for v in p0 if v["id"].startswith("T")}
    seen=set(recipe_key(v) for v in p0)
    plans=[]
    for mode in ("U","K"):
        def put(tags,seq):
            rule=proposal(tags+mode+str(len(plans)+1).zfill(4),copy.deepcopy(seq),mode)
            code=recipe_key(rule)
            if code not in seen:
                seen.add(code);plans.append(rule)
        start=parent["TU0095" if mode=="U" else "TK0398"]["rings7"]
        def first(n=18,r=13,z=4,p=-39,span=7,dr=-2,e=0):
            return layer(n,r,z,p,-60 if e else None,every=e or 1,span=span,dr=dr)
        def centre(n=26,r=13,d=12,amp=1,span=10,dr=-3,p=0,deep=-50,e=1,ph=0,mix=.70,shift=0):
            t=mix if mode=="K" else 0
            return layer(n,r,-d,p,deep,every=e,phase=ph,span=span,dr=dr,start=shift,
                         gx=-.88*amp*(1.-t),gh=-.8*amp*t,ph=-.42*t,bx=-.25*(1.-t))
        a=[first(n) for n in (12,14,16,18,20,22)]
        a+=[first(*q) for q in [(16,12,4,-40,6,-2),(18,14,4,-42,7,0),(16,14,3,-40,8,-2),
                                 (18,14,3,-38,8,-3),(18,13,3,-41,8,-3),(18,13,3,-43,9,0),(16,13,2,-38,10,-4),
                                 (16,12,3,-39,8,-2),(20,13,2,-39,10,-4),(14,12,3,-40,7,2),
                                 (20,13,3,-38,10,-2),(16,13,4,-36,7,-2,4),(20,12,2,-35,9,-2,5),
                                 (18,13,3,-37,8,-2,6)]]
        b=[centre(n) for n in (20,22,24,26,28,30,32,34)]
        b+=[centre(*q) for q in [(26,14,12,1,10,-4,0,-49),(28,14,13,1,12,-4,0,-49),
            (28,13,13,1.15,12,-3,0,-50),(28,13,12,.85,10,-3,0,-46),(30,14,13,.85,12,-3,0,-52),
            (30,13,13,1.1,12,-4,0,-48),(30,14,12,1,11,0,0,-51),(30,12.5,12,1,10,-3,0,-46),
            (26,14,11,.75,11,-4,0,-52),(26,13,13,1.2,12,-3,0,-51),(28,13,12,.8,11,-5,-2,-50,1,.5),
            (32,14,12,.93,12,-4,0,-52,2,0),(32,13,12,1,12,-4,0,-50,2,.5),
            (34,13,12,1,10,-3,-1,-50,2,0),(36,14,13,1.1,12,-4,0,-50,2,.5),
            (30,13,12,1,10,-3,0,-50,2),(34,14,12,1.0,12,-4,0,-49,2,.5,.75,1),
            (28,13,12,.86,13,-4,0,-47,1,.5,.40),(28,14,13,1.05,13,-4,0,-51,1,0,1.),
            (30,13,12,1,11,-3,0,-50,1,.5,.25),(32,13,12,1,10,-3,0,-47,1,.5,.35)]]
        c=[layer(n,r,h,p,phase=phi) for n,r,h,p,phi in [
            (24,14,7.5,-28,0),(24,15,7,-27,.5),(26,14,7.5,-28,0),(28,14,7.5,-28,0),
            (26,14,6.5,-26,0),(28,14,6.5,-26,0),(26,15,7,-26,0),(28,15,7,-26,0),
            (24,13.5,7,-28,0),(26,13,7.5,-30,0),(28,13,6.5,-26,0),(28,14,7,-26,.5),
            (30,15,6.5,-25,0),(30,14,7,-29,.5),(32,14,7.5,-28,0),(26,14,6,-24,.5),
            (28,15,7.5,-27,-.5),(24,14,7,-26,0),(24,13,7.5,-32,0)]]
        for j,bank in enumerate([a,b,c]):
            for x in bank:
                seq=copy.deepcopy(start);seq[j]=x;put("T",seq)
        for ii,jj,kk in itertools.product([1,2,3,4],[2,3,4,5,6,19,21],[0,2,3,6]):
            put("T",[a[ii],b[jj],c[kk]])
        for row in qmc.Sobol(d=3,scramble=True,seed=822913).random_base2(8):
            put("T",[v[int(q*len(v))] for v,q in zip([a,b,c],row)])
        # Controlled 104-image families with no individual bearing edits.
        for n in [56,64,72]:
            combos={
                56:[(10,22,24,5,1,1),(12,20,24,3,1,1),(10,24,22,5,1,1),(12,22,22,3,1,1)],
                64:[(14,26,24,1,1,0),(16,24,24,1,1,0),(12,28,24,1,1,0),(16,22,26,0,0,0),(12,26,26,3,1,0)],
                72:[(14,32,26,0,1,0),(16,32,24,0,1,0),(16,28,28,4,1,0),
                    (20,28,24,5,1,0),(18,26,28,3,1,0),(18,30,24,9,1,0),(18,28,26,0,1,0)]
            }[n]
            for at,bt,ct,ctop,cmid,cbase in combos:
                if (at//ctop if ctop else 0)+(bt//cmid if cmid else 0)+(ct//cbase if cbase else 0)!=104-n:continue
                for a0,b0,c0 in [(3,3,0),(8,9,6),(10,12,3),(15,15,4),(3,16,9),(3,9,7)]:
                    a1=copy.deepcopy(a[a0]);a1["n"]=at
                    if ctop:a1.update(second=-55.,p=-29. if ctop==1 else -35.,every=ctop,start=0)
                    b1=copy.deepcopy(b[b0]);b1.update(n=bt,every=cmid,start=0)
                    c1=copy.deepcopy(c[c0]);c1["n"]=ct
                    if cbase:c1.update(p=0.,second=-28.,every=cbase,start=0)
                    seq=[a1,b1,c1]
                    trial,_=regular(proposal("test",seq,mode),observe(44.) if mode=="U" else observe(44.,39.,31.))
                    assert trial.count==n and trial.photos==104
                    put("J",seq)
    return plans
if __name__=="__main__":
    menu=planlist()
    save(R7/"three.json",dict(version=1,menu=menu+[old("MixU"),old("U20")],source=digest(ROOT/"src/three7.py"),
        pilot=digest(OUT/"variants_rank.csv"),scope="Refine 3-turn sloped sweeps. J arms also keep 104 frames at 56/64/72 stops, deterministic tilt cycles."))
    print(len(menu),"new stepped three-turn schedules")
