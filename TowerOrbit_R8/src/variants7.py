"""More independent ways to share the same camera centres. All choices are periodic."""
from menu7 import *
def registry():
    plans=[]
    seen=set()
    policies=read(R7/"wide.json")["menu"]
    for p in policies:seen.add(recipe_key(p))
    def add(prefix,mode,seq):
        rule=proposal(prefix+mode+str(len(plans)+1).zfill(4),seq,mode)
        code=recipe_key(rule)
        if code not in seen:
            seen.add(code);plans.append(rule)
    for mode in ["U","K"]:
        t=0 if mode=="U" else .70
        def mid(n,r,z,ratio=1,span=0,dr=0,stride=1,shift=0,deep=-51,phase=0):
            return layer(n,r,z,0,deep,every=stride,start=shift,span=span,dr=dr,phase=phase,gx=-.88*ratio*(1-t),gh=-.80*ratio*t,ph=-.42*t,bx=-.25*(1-t))
        # Equal shutter count as MixU. Confirm whether redistributing the planes alone is sufficient.
        for n,counts,pattern in [(72,[14,16,18,24],[0,2,1,4]),(64,[12,16,16,20],[3,1,1,5]),(56,[10,12,14,20],[5,1,1,1])]:
            for rs in [(12,12,12,14),(10,12,12,14),(10,11,11,14),(11,11,11,13),(10,10,12,14),(10,10,10,13),(10,11,13,14),(10,11,12,15)]:
                for spiral in [False,True]:
                    a,b,c,d=counts;i,j,f,l=pattern
                    rings=[layer(a,rs[0],4,-43,-62 if i else None,every=i or 1),
                        layer(b,rs[1],-7,0,-45,every=j,phase=.5 if spiral else 0),
                        mid(c,rs[2],-15 if spiral else -13,1.05 if spiral else 1,3 if spiral else 0,deep=-48 if rs[2]<=12 else -53),
                        layer(d,rs[3],7.5,-28,-49,every=l,phase=.5 if spiral else 0) if l>1 else layer(d,rs[3],7.5,0,-28)]
                    add("E",mode,rings)
        # 3 turns with different vertical spans, including a stepped descent at variable radius.
        top=[layer(14,12,4,-43),layer(16,14,5,-43),layer(18,13,3,-40,span=6),layer(16,12,3,-41,span=6,dr=3),
             layer(16,13,4,-40,-62,every=4),layer(18,13,4,-39,span=7,dr=-2)]
        core=[mid(n,r,z,ratio=g,span=s,dr=dr,deep=p,phase=ph) for n,r,z,g,s,dr,p,ph in [
            (20,13,-10,1,0,0,-50,0),(24,14,-10,1,3,0,-53,.5),(20,13,-11,1,6,0,-48,0),
            (24,12,-11,.9,9,2,-47,.5),(26,14,-11,.75,10,0,-54,0),(26,13,-12,1,10,-3,-50,0),
            (24,14,-12,1,6,0,-49,.5),(22,12,-10,.85,7,-2,-46,0),(20,13,-12,1,3,0,-50,0)]]
        floors=make([(24,14,7.5,-28),(26,14,7.5,-28),(22,13,6.5,-26),(24,13.5,7,-29),(28,14,6,-24),(24,14,5.5,-21)])
        for row in qmc.Sobol(d=3,scramble=True,seed=51122).random_base2(6):
            add("T",mode,[b[int(u*len(b))] for b,u in zip([top,core,floors],row)])
        # Four stepped descents, with or without a radius change. All photography from rest.
        slopedA=[layer(12,11,3.8,-41,span=5,dr=d) for d in [0,-2,2]]+[layer(14,12,4,-41,span=6,dr=3)]
        slopedB=[layer(n,r,-4.8,0,-43 if stride else None,every=stride or 1,span=5,dr=d,replace=rep,phase=ph)
                  for n,r,d,stride,rep,ph in [(16,12,0,0,False,0),(16,12,2,4,True,.5),(18,13,-2,2,True,0),(16,12,-3,4,False,0),(18,13,2,0,False,.5)]]
        slopedC=[mid(n,r,-14,1,s,d,stride=k,deep=p) for n,r,s,d,k,p in [
              (20,13,6,2,2,-50),(20,12,7,0,1,-47),(16,12,6,-2,1,-47),(20,13,7,-2,2,-52),(18,12,6,2,1,-47),(22,13,7,0,2,-53)]]
        for row in qmc.Sobol(d=4,scramble=True,seed=51225).random_base2(6):
            add("S",mode,[b[int(u*len(b))] for b,u in zip([slopedA,slopedB,slopedC,floors],row)])
        # Carry downward looks on every kth stop of the second ring instead of one horizontal shot.
        tops=[layer(12,10,4,-43),layer(12,12,4,-43),layer(10,11,4,-42),layer(14,12,4,-44),layer(12,11,4,-42)]
        upper=[layer(n,r,z,0,p,every=k,phase=ph,replace=True) for n,r,z,k,p,ph in [
            (20,14,-7,2,-45,0),(16,13,-7,2,-45,0),(16,12,-7,2,-45,.5),(18,13,-7,3,-43,0),
            (16,12,-7,4,-41,.5),(18,12,-6,2,-37,0),(20,13,-7,4,-45,0),(16,11,-7,2,-38,.5)]]
        lower=[mid(n,r,z,1,s,d,stride=k,shift=offset,deep=p,phase=ph) for n,r,z,s,d,k,offset,p,ph in [
           (18,14,-13,0,0,2,1,-53,0),(22,14,-13,0,0,2,0,-53,0),(20,13,-13,0,0,2,1,-51,0),
           (20,13,-13,3,-2,2,0,-48,.5),(20,14,-15,3,0,2,0,-51,.5),(18,13,-13,3,0,1,0,-50,0),
           (24,14,-13,0,0,3,0,-52,0),(20,12,-15,3,0,1,0,-49,0),(16,13,-13,0,0,1,0,-51,.5),
           (18,12,-13,4,2,2,0,-48,0),(18,13,-15,3,0,2,0,-48,0),(20,12,-14,0,0,2,1,-50,0)]]
        for row in qmc.Sobol(d=4,scramble=True,seed=823433).random_base2(7):
            add("W",mode,[b[int(u*len(b))] for b,u in zip([tops,upper,lower,floors],row)])
    return plans
if __name__=="__main__":
    plans=registry()
    menu=plans+[old("MixU"),old("U20")]
    save(R7/"variants.json",dict(version=1,menu=menu,formulas=digest(ROOT/"src/variants7.py"),
              sets="E equal 104 frames at shorter radii, T three-level options, S three ramped upper levels and a horizontal base, W periodic replacement on ring 2.",
              protocol=digest(R7/"registration.json")))
    print("New family trials",len(plans))
