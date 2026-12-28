"""Training stage 3. Cross short upper views with a longer downward sweep, full-size ground circle and rough-height prior."""
from pilot8 import *
from pathlib import Path
def formulas():
    tops=[layer(n,r,z,p,span=sp) for n,r,z,p,sp in [(12,10,3,-38,4),(14,11,3,-38,4),(14,12,3,-44,4),(14,12,4,-41,6),
           (16,14,5,-44,0),(12,12,4,-42,4),(12,11,4,-43,6),(14,13,3,-35,4),(16,12,3,-34,5)]]
    sides=[layer(n,r,z,p,span=sp,phase=ph) for n,r,z,p,sp,ph in [(18,11,-5.5,-11,2,0),(20,12,-6.5,-11,2,0),
     (18,13,-6,-16,4,0),(18,12,-6,-12,2,.5),(20,13,-6,-12,2,0),(20,12,-6,-14,2,.5),
     (18,14,-6,-10,2,.5),(20,12,-6.5,-16,2,0),(16,11,-6,-14,2,0),(18,12,-6,-15,4,0),
     (20,13,-6,-8,4,0),(20,12,-6.5,-12,0,.5)]]
    mid=[]
    for mode in "UK":
        for n,r,z,sp,dr,gx in [(20,14,-13,6,-2,-.88),(22,14,-13,6,-2,-.88),(22,14,-13,10,-4,-.88),(24,14,-13,10,-4,-.88),
            (22,14,-14,8,-2,-.88),(24,14,-13,10,-2,-1.1),(24,14,-13,12,-4,-.88),
            (22,13,-13,8,-2,-1.13),(20,13,-13,6,-2,-.88),(22,14,-14,10,-2,-1.15),(24,14,-14,10,-4,-1.18)]:
            b=core(n,r,z,span=sp,dr=dr,gx=gx)
            if mode=="K":b.update(gx=.3*gx,gh=-.56,bx=-.075,ph=-.294)
            mid.append((mode,b))
    bottoms=[bottom(n,r,z,p,phase) for n,r,z,p,phase in [(28,15,7.5,-27,-.5),(26,15,7.5,-27,-.5),(24,15,7.5,-27,-.5),
        (28,15,8.5,-29,-.5),(24,15,8.5,-29,-.5),(28,15,6.5,-25,-.5),(28,14,7.5,-28,-.5),(28,15,7.5,-25,0),
        (26,14,8,-27,-.5),(28,15,9,-30,-.5),(28,14,6,-23,-.5),(28,15,5.5,-23,-.5),(26,15,7,-26,-.5),(28,15,8,-28,-.5)]]
    rng=np.random.default_rng(21847119);opts=[];seen=set()
    def append(a,b,c,d):
        mode,m=mid[c];banks=[tops[a],sides[b],m,bottoms[d]]
        key=(a,b,c,d)
        if key in seen:return
        seen.add(key);opts.append(proposal("R8"+mode+str(len(opts)).zfill(5),banks,mode))
    for a,b in [(1,0),(2,1),(4,2),(0,1),(6,5),(3,9)]:
        for c in [1,2,3,5,8,12,13,14,16,19]:
            for d in range(len(bottoms)):append(a,b,c,d)
    for _ in range(2450):
        append(*(int(rng.integers(len(group))) for group in [tops,sides,mid,bottoms]))
    valid,budget=viability(opts,91.85)
    # Three-turn controls share all optical centres except the ground ring.
    for base in historical(["R7U","R7K"]):
        for i,b in enumerate(bottoms):
            q=copyrule(base,"Ground"+base["mode"]+str(i).zfill(2))
            q["rings7"][-1]=b
            valid.append(q)
    save(RULES/"refine8.json",dict(menu=ctrl()+valid,training="R7 development layouts and the BlockR learning masks. Ground contrasts share the same azimuth and middle geometry unless the ground treatment changes them."))
    table(OUT/"refine8_budget.csv",budget)
    print(len(opts),len(valid))
if __name__=="__main__":
    if not (RULES/"refine8.json").exists():formulas()
    if "archive" in sys.argv:probe("refine8")
    if "learn" in sys.argv:train7("refine8",read(RULES/"refine8.json")["menu"])
