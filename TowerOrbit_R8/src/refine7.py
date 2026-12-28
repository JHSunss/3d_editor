"""Second-pass factor refinement on learn7 only. No ranking by the reference or final tests."""
from menu7 import *
import pandas as pd
def near():
    wide=read(R7/"wide.json")["menu"]
    wide0={v["id"]:v for v in wide if v["id"].startswith("P")}
    rank=pd.read_csv(OUT/"wide_rank.csv")
    seen=set(recipe_key(t) for t in wide+read(R7/"variants.json")["menu"])
    batch=[];parents={}
    for mode in ("U","K"):
        z=rank.loc[(rank["mode"]==mode)&rank.rule.isin(wide0)].sort_values(["priority","cost","rule"],ascending=[False,True,True])
        seeds=[]
        for c in [z.cost<=85,z.largest<=85,z.cost<=82,z.cost<=89,z.cost<=92.2]:
            for key in z[c].rule.iloc[:2]:
                if key not in seeds:seeds.append(key)
        parents[mode]=seeds
        def put(seq,source):
            x=proposal("F"+mode+str(len(batch)+1).zfill(4),copy.deepcopy(seq),mode)
            code=recipe_key(x)
            if code in seen:return
            seen.add(code);batch.append(x)
        tops=[layer(n,r,p,angle,span=span,dr=dr) for n,r,p,angle,span,dr in [
           (10,9,3,-40,0,0),(12,9.5,4,-43,0,0),(10,10,3,-40,0,0),(12,10,4,-45,0,0),(14,10,4,-42,0,0),
           (12,11,4,-42,0,0),(10,11,4,-43,3,0),(12,12,4,-43,4,0),(12,12,4,-45,0,-2),(14,13,5,-43,0,0)]]
        upr=[layer(n,r,z,p,sh,every=f,replace=bool(sh and replace),phase=ph,span=s,dr=dr) for n,r,z,p,sh,f,replace,ph,s,dr in [
          (14,12,-7,0,None,1,0,0,0,0),(16,12,-7,0,None,1,0,0,0,0),(16,11,-7,0,None,1,0,0,0,0),
          (14,13,-7,0,-45,2,1,0,0,0),(16,12,-7,0,-42,2,1,0,0,0),(18,13,-7,0,-45,2,1,0,0,0),
          (16,13,-7,0,-45,4,1,0,0,0),(16,12,-7,0,-45,4,0,0,0,0),(18,12,-7,0,-45,3,1,.5,0,0),
          (20,13,-7,0,-45,2,1,0,0,0),(20,14,-7,0,-45,2,1,0,0,0),(12,12,-7,0,-45,3,0,0,0,0),
          (16,13,-6.5,-10,None,1,0,.5,0,0),(18,12,-7,-13,None,1,0,0,0,0),(16,12,-7,0,-38,2,1,0,3,-2),
          (18,14,-7,0,-45,3,1,0,0,0),(16,13,-7,0,-55,2,1,.5,0,0),(16,12,-7,0,-35,2,1,0,0,0)]]
        mid=[]
        for n,r,d0,span,dr,stride,p2 in [(20,13,16,3,0,1,-48),(20,13,16,3,0,2,-48),(18,13,16,3,0,1,-48),
            (20,12,14,4,-2,1,-48),(20,12,14,4,2,2,-48),(22,13,13,0,0,2,-51),(20,14,13,0,0,2,-53),
            (22,14,13,0,0,2,-53),(22,13,16,3,0,2,-48),(20,12,14,3,0,2,-51),(18,13,15,4,0,2,-50),
            (20,13,13,0,0,2,-50),(20,13,15,0,0,1,-50),(18,13,13,0,0,1,-50),(16,12,14,3,0,1,-47),
            (24,14,15,4,0,3,-50),(22,14,14,6,-3,2,-48),(22,14,14,0,0,1,-52)]:
            k=.65 if mode=="K" else 0
            mid.append(layer(n,r,-d0,0,p2,every=stride,span=span,dr=dr,gx=-.88*(1-k),gh=-.8*k,ph=-.42*k,bx=-.25*(1-k)))
        base=[layer(n,r,h,p,phase=phase) for n,r,h,p,phase in [
            (24,14,7.5,-28,0),(24,13,7.5,-32,0),(24,13,6.5,-27,0),(26,14,7,-27,0),
            (26,14,6.5,-25,0),(26,15,7,-26,0),(27,14,7,-26,0),(28,14,7,-27,0),
            (28,15,7,-25,0),(28,13,6.5,-27,0),(26,13,6.5,-27,.5),(28,13,7,-27,.5),
            (30,14,7,-26,.5),(32,13,7,-27,0),(26,14,5.5,-23,0),(22,14,6.5,-26,0),
            (24,14,7,-26,.5),(24,13.5,7,-28,0),(26,13,7,-28,0),(28,14,7.5,-28,0)]]
        options=[tops,upr,mid,base]
        for j,key in enumerate(seeds[:6]):
            rings=wide0[key]["rings7"]
            for t,bank0 in enumerate(options):
                for v in bank0[::1 if j<3 else 2]:
                    seq=copy.deepcopy(rings);seq[t]=v;put(seq,key)
        for choice in qmc.Sobol(d=4,scramble=True,seed=701866).random_base2(8):
            seq=[o[int(q*len(o))] for o,q in zip(options,choice)]
            put(seq,"cross")
        for i in [0,2,5,7]:
            for u in [4,5,9,10]:
                for t in [1,6,7,8]:
                    for b in [0,5]:
                        put([tops[i],upr[u],mid[t],base[b]],"pitch")
    print("Expanded targeted trial count",len(batch),parents)
    save(R7/"focus.json",dict(version=1,menu=batch+[old("MixU"),old("U20")],parents=parents,
        based_on=digest(OUT/"wide_rank.csv"),method=digest(ROOT/"src/refine7.py"),
        scope="Search whole-ring replacements, sparse complementary pitches, shorter upper circles and denser base. Prior-specific coefficients only in K."))
if __name__=="__main__":near()
