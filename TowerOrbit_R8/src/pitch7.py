"""Confirm the low-energy four-sweep neighbourhood suggested by the in-development replacements.
Subsequences are fully periodic (no irregular azimuth, no per-site bearing mask)."""
from menu7 import *
def energy_check(rule):
    mixed=rule["mode"]=="K"
    y=regular(rule,observe(45.,40.,31.) if mixed else observe(45.))[0]
    return energy(components(y))["cost"]
def recipes():
    earlier=read(R7/"focus.json")["menu"]
    names={q["id"]:q for q in earlier}
    leaders=["FU0021","FU0240","FK1003","FK1012","FK1123","FK0986"]
    basebook=[names[k] for k in leaders]
    seen={recipe_key(k) for f in ["focus","wide","variants","three"] for k in read(R7/(f+".json"))["menu"]}
    plans=[]
    for mode in ("U","K"):
        def put(seq,tag="B",filter0=False):
            x=proposal(tag+mode+str(len(plans)+1).zfill(4),copy.deepcopy(seq),mode)
            code=recipe_key(x)
            if code in seen:return
            if filter0:
                e=energy_check(x)
                if e>85.5 or e<72:return
            plans.append(x);seen.add(code)
        # 82 stops are not required. Shift saving towards the top and the short second sweep.
        top=[layer(*a,span=d,dr=dr) for a,d,dr in [
          ((10,11,4,-43),3,0),((12,9.5,4,-43),0,0),((12,11,4,-42),0,0),
          ((10,10,3,-40),0,0),((12,10,4,-42),3,0),((10,12,4,-43),3,0),
          ((12,11,4,-40),4,-2),((10,10.5,4,-43),4,-2),((14,11,3,-38),0,0),
          ((10,11,3,-40),4,-2),((12,10.5,4,-40),4,2),((10,9,3.5,-39),0,0),
          ((8,11,4,-43),3,0),((9,10,4,-40),0,0),((12,12,4,-43),3,0)]]
        upper=[layer(n,r,-d,p,q,every=step,start=st,phase=phase,replace=True) for n,r,d,p,q,step,st,phase in [
          (20,14,7,0,-45,2,0,0),(18,14,7,0,-45,2,0,0),(16,14,7,0,-45,2,0,0),(16,12,7,0,-45,2,0,0),
          (18,13,7,0,-45,2,0,0),(20,13,7,0,-45,2,0,0),(18,13,7,0,-45,2,1,.5),(18,12,7,0,-45,2,0,.5),
          (16,13,7,0,-45,2,0,0),(20,14,7,0,-36,2,0,0),(16,14,7,0,-40,2,1,0),
          (18,14,7,0,-50,2,1,.5),(18,14,7,0,-45,3,0,0),(20,14,7,0,-45,4,0,0),
          (16,12,7,0,-39,2,1,0),(20,13,6,0,-43,2,1,.5),(16,13,8,0,-45,2,1,0),
          (14,13,7,0,-40,2,0,.5),(18,13,6.5,-4,-42,2,0,.5)]]
        middle=[]
        for n,r,d,span,dr,e,p,deep,phase,f,tr in [
          (20,13,16,3,0,1,0,-48,0,1.05,.65),(18,13,16,3,0,1,0,-48,0,1.05,.65),
          (20,13,15,4,0,1,0,-47,0,1.,.55),(20,13,16,4,-2,1,0,-47,.5,1.05,.75),
          (18,13,16,4,-2,1,0,-48,0,1.05,.65),(18,12.5,15,3,0,1,0,-48,.5,1.,.7),
          (20,12,16,3,0,1,0,-45,0,1.05,.65),(20,14,16,3,0,1,0,-52,0,1.05,.65),
          (20,14,14,0,0,1,0,-53,0,1.,.65),(22,14,14,0,0,1,0,-53,0,1.,.65),
          (22,13,15,3,0,2,0,-49,0,1.,.7),(20,13,16,3,0,2,0,-48,0,1.05,.65),
          (22,14,15,3,-2,2,0,-48,0,1.,.8),(20,13,15,4,0,2,-2,-50,.5,1.,.8),
          (20,13,13,3,0,1,0,-50,0,1.,1.),(20,13,16,4,2,1,0,-50,.5,1.,.5),
          (20,13,16,6,-3,1,0,-48,.5,1.,.5),(19,13,16,3,0,1,0,-48,0,1.05,.65)]:
            k=tr if mode=="K" else 0
            middle.append(layer(n,r,-d,p,deep,every=e,phase=phase,span=span,dr=dr,gx=-.88*f*(1-k),gh=-.8*f*k,ph=-.42*k,bx=-.25*(1-k)))
        lower=[layer(n,r,h,p,phase=q) for n,r,h,p,q in [
          (24,14,7.5,-28,0),(26,14,7,-27,0),(26,15,7,-26,0),(28,14,7,-27,0),
          (28,13,7,-27,.5),(26,13,7,-29,.5),(24,13.5,7,-28,0),(26,13.5,7,-28,0),
          (26,14.5,7.5,-27,.5),(28,14,7.5,-28,0),(28,14,6.5,-27,0),(30,14,7,-28,0),
          (24,13,7.5,-32,0),(24,14,7.5,-30,.5),(28,13,7,-28,0)]]
        for x in qmc.Sobol(d=4,scramble=True,seed=713236).random_base2(10):
            seq=[bank[int(d*len(bank))] for bank,d in zip([top,upper,middle,lower],x)]
            put(seq,filter0=True)
        for t in basebook:
            if t["mode"]!=mode:continue
            for i,ls in enumerate([top,upper,middle,lower]):
                for opt in ls:
                    seq=copy.deepcopy(t["rings7"]);seq[i]=opt
                    put(seq,tag="D",filter0=False)
    return plans
if __name__=="__main__":
    q=recipes();print("R7 pitch neighbourhood",len(q),flush=True)
    save(R7/"pitch.json",dict(version=1,menu=q+[old("MixU"),old("U20")],parents=digest(OUT/"focus_rank.csv"),method=digest(ROOT/"src/pitch7.py"),
      design="Check short first and phased second ring, periodic lower tilts, and tapered sweep with all or half of the third-ring low photographs. Choose on learn7 only."))
