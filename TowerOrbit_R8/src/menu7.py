"""Broad fixed schedules. Angular distributions and periodic tilts are formulas, never individual hand edits."""
from paths7 import *
from scipy.stats import qmc
import itertools,copy
def make(levels):
    return [layer(*s) for s in levels]
def recipe_key(p):
    return json.dumps({k:v for k,v in p.items() if k!="id"},sort_keys=True)
def bank(mode):
    # First sweep. Ring properties are inseparable units to keep the menu bounded and reproducible.
    top=make([(16,14,5,-43),(12,14,5,-43),(10,13,5,-43),(12,12,4,-42),(14,12,4,-41),
              (12,11,4,-42),(10,11,4,-40),(12,10,3,-40),(10,10,3,-39),(12,12,5,-46),(14,13,5,-44),(14,11,3,-38)])
    top+=[layer(12,12,4,-42,span=4,dr=-2),layer(14,11.5,4,-42,span=4),layer(10,11,4,-43,span=3),layer(12,12,5,-43,phase=.5)]
    upper=[]
    for n,r,z,p,g in [(20,14,-7,0,0),(18,14,-7,0,0),(18,13,-7,0,-.25),(16,13,-6.5,0,0),
         (16,12,-7,0,-.2),(16,11,-7,-3,0),(14,12,-7,0,0),(12,12,-7,0,0),(18,12,-6,-5,0),(20,13,-7,0,0)]:
        upper.append(layer(n,r,z,p,gx=g))
    upper+=[layer(n,r,z,0,-45,every=q,phase=phase,gx=beta) for n,r,z,q,phase,beta in [
              (16,13,-7,4,0.,0.),(16,12,-7,4,.5,0.),(20,14,-7,4,0.,0.),(16,13,-7,2,0.,0.),
              (18,14,-7,3,.5,-.20),(12,12,-7,2,.5,0.),(14,13,-6,2,0.,0.),
              (16,12,-7,4,0.,-.25),(18,12,-7,3,0.,0.),(20,12,-7,5,.5,0.)]]
    upper+=[layer(16,13,-7,0,-39,every=4,replace=True),layer(18,13,-7,0,phase=.5),
            layer(16,12,-7,0,-43,every=4,span=2,dr=2),layer(16,13,-7,0,span=3,dr=-2,phase=.5)]
    lower=[]
    for n,r,z,g,q,deep,span,dr,phase in [
       (22,14,-13,1,1,-53,0,0,0),(20,14,-13,1,1,-53,0,0,0),(20,13,-13,1,1,-50,0,0,0),
       (18,14,-13,1,1,-53,0,0,0),(18,13,-13,1,1,-49,0,0,0),(18,12,-13,1,1,-48,0,0,0),
       (16,13,-13,1,1,-51,0,0,0),(16,12,-13,1,1,-48,0,0,0),(16,11,-12,.9,1,-46,0,0,0),
       (16,12,-15,1.15,1,-49,3,0,.5),(18,13,-16,1.05,1,-48,3,0,0),(20,13,-16,1.05,1,-48,3,0,0),
       (18,12,-14,1.1,1,-49,4,2,0),(20,12,-14,1.1,1,-48,4,-2,0),(16,13,-14,1,1,-50,4,0,.5),
       (18,14,-13,1,2,-51,0,0,0),(20,13,-13,1,2,-51,0,0,0),(22,14,-13,1,2,-53,0,0,0),
       (18,13,-16,1.05,2,-48,3,0,0),(20,13,-16,1.05,2,-48,3,0,0),(20,14,-14,1,2,-48,4,0,.5),
       (18,12,-13,1,2,-48,0,0,.5),(20,12,-13,1,2,-49,0,0,0),(22,13,-14,1,2,-48,3,0,.5)]:
        trust=0. if mode=="U" else (.65 if z<-13 else 1.)
        lower.append(layer(n,r,z,0,deep,every=q,phase=phase,span=span,dr=dr,gx=-.88*g*(1-trust),gh=-.8*g*trust,ph=-.42*trust,bx=-.25*(1-trust)))
    floor=make([(24,14,7.5,-28),(26,14,7.5,-28),(24,13,7.5,-32),(22,13,7.5,-32),(24,14,6.5,-27),
                 (26,14,6.5,-27),(24,13,6.5,-26),(22,14,6.5,-26),(28,14,6.5,-27),(24,14,6,-24),
                 (22,13,6,-25),(26,13,7,-29),(24,12,6,-24),(20,13,6,-24),(22,14,7,-27),(26,15,7,-26)])
    floor+=[layer(n,r,z,p,phase=.5) for n,r,z,p in [(24,14,7.5,-28),(24,14,6.5,-27),(26,14,7,-26),(24,13,7,-28)]]
    floor+=[layer(n,r,z,0,p,every=1) for n,r,z,p in [(20,13,6.5,-28),(18,14,6.5,-30)]]
    floor+=[layer(24,14,6,-24,0,every=6,replace=True),layer(24,14,6.5,-25,0,every=6,replace=True,phase=.5)]
    return [top,upper,lower,floor]

def wide():
    both=[]
    # Paired sampling of the same menu followed by factorized changes around the most relevant controls.
    for mode in ("U","K"):
        chains=bank(mode);choices=[]
        for row in qmc.Sobol(d=4,scramble=True,seed=701033).random_base2(8):
            ix=tuple(int(u*len(b)) for u,b in zip(row,chains))
            if ix not in choices:choices.append(ix)
        for ref in [(0,0,0,0),(5,3,16,0),(6,11,15,0),(1,0,19,4)]:
            for a,l in enumerate(chains):
                if ref!= (0,0,0,0) and a not in [0,2,3]:continue
                for m in range(0,len(l),1 if ref in [(0,0,0,0),(5,3,16,0)] else 3):
                    v=list(ref);v[a]=m;v=tuple(v)
                    if v not in choices:choices.append(v)
        for j,inds in enumerate(choices):
            key=f"P{mode}{j+1:04d}";seq=[b[i] for b,i in zip(chains,inds)]
            both.append(proposal(key,seq,mode))
    return both

def create():
    c=read(R7/"controls.json")
    variants=wide()
    assert len(set(map(recipe_key,variants)))==len(variants)
    menu=variants+c
    save(R7/"wide.json",dict(version=1,menu=menu,exploratory=len(variants),controls=len(c),
       designs="Sobol samples plus whole-ring factor contrasts. No parameter output from the held-out layouts.",
       geometry_source=digest(ROOT/"src/menu7.py"),planner=digest(ROOT/"src/paths7.py"),
       protocol=digest(R7/"registration.json"),scenes=digest(R7/"cohorts7.json")))
    print("R7 first search",len(variants),len(c))
if __name__=="__main__":create()
