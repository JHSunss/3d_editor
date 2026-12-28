"""A second set of regular upper and middle sweeps. Counts and orientations do not read a layout."""
from pilot8 import *
def make():
    opts=[];seen=set()
    def register(k,l):
        s=json.dumps(l,sort_keys=True)
        if s in seen:return
        seen.add(s);opts.append(proposal("S8"+k+str(len(opts)).zfill(5),l))
    # Three turns with the first sweep centered below the mark and a steeper look at recurring stops.
    orientation=[]
    for n,r,z,span in [(24,14,-4,4),(24,13,-5,2),(24,13,-5,0),(24,14,-6,2),(24,14,-6,0),
                    (28,14,-5,2),(28,14,-6,2),(28,13,-5,0),(26,14,-6,4),(26,13,-4.5,4),
                    (28,15,-5,0),(24,15,-6,4),(24,15,-5,0),(26,12,-5,2)]:
        for p in (0,-3,-6,-9,-12):
            orientation.append(layer(n,r,z,p,span=span))
            for pitch in [-31,-44]:
                orientation.append(layer(n,r,z,p,pitch,every=2,span=span))
    mid3=[core(n,r,z,p=-1,span=sp,dr=dr) for n,r,z,sp,dr in [
       (24,14,-12,8,-2),(24,14,-13,10,-4),(24,14,-14,8,-2),(24,14,-11,6,0),(26,14,-13,8,-4),
       (24,14,-13,6,0),(26,14,-11,6,0),(24,14,-10,6,-2),(24,13,-13,0,0)]]
    for i,(a,b) in enumerate(itertools.product(orientation,mid3)):register("T",[a,b,bottom(26)])
    # Keep a complete high lateral sweep, shorten the top sweep and test a compact, tilted middle.
    small=[layer(n,r,z,p,span=span) for n,r,z,span in [(10,9,2,2),(12,9,2,4),(12,10,3,4),(12,11,2,2),(14,10,2,4),(14,11,2,6)] for p in (-40,-32)]
    side=[layer(n,r,z,p,span=sp,phase=phase) for n,r,z,sp,phase in [
       (20,12,-6.5,2,0),(20,12,-6.5,2,.5),(20,13,-6,2,0),(20,13,-6,4,.5),(20,13,-6,0,0),
       (20,14,-6.5,2,0),(22,13,-6.5,2,0),(22,12,-6,2,0),(22,12,-6,0,.5),
       (24,13,-6,2,0),(24,12,-6.5,2,0),(18,13,-5,4,0),(18,14,-6,2,.5)] for p in (-4,-9,-13)]
    mid4=[core(n,r,z,span=span,dr=dr) for n,r,z,span,dr in [(20,13,-13,6,-2),(20,14,-12,4,-2),(22,14,-13,6,-2),(22,13,-12.5,6,-2),(22,14,-14,8,-3)]]
    for a,b,c in itertools.product(small,side,mid4):
        register("F",[a,b,c,bottom(24)])
    picked,budget=viability(opts,88.8)
    print("Expansion",len(opts),len(picked),flush=True)
    save(RULES/"expansion8.json",dict(menu=ctrl()+picked,direct="R8 tilted head or compact high sweep with side-circle and R7 expanded framing. BlockR development only."))
    table(OUT/"expansion8_budget.csv",budget)
if __name__=="__main__":
    if not (RULES/"expansion8.json").exists():make()
    probe("expansion8")
