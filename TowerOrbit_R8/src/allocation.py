"""Post-diagnostic candidate family. One deterministic count per complete ring.
There are no target coordinates, BIM identifiers, yaw masks or shape look-ups in this planner."""
from flights import *
from scipy.stats import qmc
@dataclass(frozen=True)
class RingRoute:
    family:str
    counts:tuple
    turns:tuple
    @property
    def n(self):return self.counts[0]
    @property
    def count(self):return sum(self.counts)
    @property
    def photos(self):return self.count+sum(n if len(t)<9 else (n//int(t[8]) if t[8] and not t[10] else 0) for n,t in zip(self.counts,self.turns) if t[6])
    @property
    def code(self):
        return hashlib.sha256(json.dumps([self.counts,self.turns],separators=(",",":")).encode()).hexdigest()[:14]

# Top, second, third, optional extra, base. The third's second pitch is charged at every stop.
A0=[(12,14,5,-43),(14,14,5,-43),(16,14,5,-43),(18,14,5,-43),(16,12,4,-43),(18,12,4,-40),(14,12,5,-45),(20,14,5,-43)]
A1=[(18,14,7,.28,0),(20,14,7,.28,0),(22,14,7,.28,0),(20,14,7,0.,0),(22,14,7,0.,0),
    (18,13,5.5,0.,-8),(20,13,5.5,0.,-8),(18,12,7,0.,0)]
A2=[(18,14,13,1.,0,-53,0),(20,14,13,1.,0,-53,0),(22,14,13,1.,0,-53,0),
    (20,13,15,1.,0,-47,0),(18,13,16,1.05,-1,-48,3),(20,12,14,.92,-2,-46,0),
    (18,12,13,.8,0,-50,0),(20,13,16,1.05,-1,-48,3)]
# threshold on T, station count, radius, interpolation fraction, pitch, keep the third second exposure
A3=[None,(40,12,11,.50,-16,False),(42,14,12,.46,-21,False),(36,14,11,.55,-20,False),
    (40,12,10,.47,-14,True),(46,14,10,.42,-12,True),(32,12,11,.38,-14,True),(38,14,12,.5,-17,True)]
A4=[(22,13,7.5,-32),(24,13,7.5,-32),(26,13,7.5,-32),(28,13,7.5,-32),(22,13,6.5,-27),(24,13,6.5,-27),
    (26,13,6.5,-27),(28,13,6.5,-27),(24,14,6.,-23),(26,14,6.,-23),(24,13,5.5,-21),(24,12,6.,-25),
    (24,14,7.5,-28),(28,14,7.,-28),(26,15,6.5,-24),(20,14,6.5,-26)]
def allocated(k,obs):
    mode=k["mode"];T=obs["T"]
    assert set(obs)==({"T"} if mode=="U" else {"H","h","T"})
    x=clip((T-35.)/3.,-5.,10.)
    g=clip(obs["H"]-obs["h"]-6.,-5.,22.) if mode=="K" else x
    mix=k["trust"] if mode=="K" else 0.
    n0,r0,h0,p0=k["a"];n1,r1,drop1,slope1,p1=k["b"]
    n2,r2,drop,gain,p2,pb,span=k["c"];n3,r3,z3,p3=k["base"]
    more=k["extra"];phase=k["phase"]
    add=bool(more and T>=more[0])
    d1=clip(drop1+slope1*x,4.,12.5)
    d2=drop+gain*((1-mix)*.88*x+mix*.8*g)
    d2=max(d1+1.25+span/2.,min(d2,T-z3-(3 if add else 1)-span/2))
    p2=clip(p2-.42*mix*g,-26.,0.)
    pb=clip(pb-.25*(1-mix)*x,-67.,-37.)
    extra=0. if add and not more[5] else pb-p2
    ns=[n0,n1,n2]
    turns=[level(r0,h0,p0)+(0.,),level(r1,-d1,p1)+(phase,),
          (r2,r2,-d2+span*.5,-d2-span*.5,p2,p2,extra,0.)]
    if add:
        _,nb,rb,w,p,_=more;ns.append(nb)
        turns.append(level(rb,z3+w*(T-d2-span*.5-z3)-T,p)+(phase,))
    ns.append(n3);turns.append(level(r3,z3-T,p3)+(0. if add else phase,))
    assert all(12<=v<=28 for v in ns)
    assert all(min(t[2],t[3])+T>0 and min(t[:2])>=9. for t in turns)
    legal=all(a[3]-b[2]>=.999999 for a,b in zip(turns,turns[1:]))
    return RingRoute(mode,tuple(ns),tuple(turns)),legal

def proposal():
    # A low-discrepancy design plus explicit one-factor controls. Identical menus in the two observation classes.
    combos=[]
    def put(ix):
        if ix not in combos:combos.append(ix)
    for x in qmc.Sobol(d=5,scramble=True,seed=12511).random_base2(7):
        a,b,c,e,d=[int(y*m) for y,m in zip(x,[8,8,8,8,16])]
        put((a,b,c,e,d))
        put((a,b,c,0,d))
    for d in range(16):
        for a,b,c,e in [(2,3,2,0),(2,3,2,1),(1,4,1,5),(3,2,1,0)]:
            put((a,b,c,e,d))
    for e in range(8):put((2,1,1,e,5))
    # No change at an individual bearing, and no conditional selection by visibility.
    return [dict(id="B"+mode+str(i+1).zfill(3),mode=mode,family6="allocation",a=A0[a],b=A1[b],c=A2[c],
             base=A4[d],extra=A3[e],trust=1.,phase=0.) for mode in ["U","K"] for i,(a,b,c,e,d) in enumerate(combos)]
def save_proposal():
    candidates=proposal();root=ROOT/"rules"
    save(root/"allocate.json",candidates)
    save(root/"alloc_protocol.json",dict(version=1,post_diagnostic=True,old_lock=digest(root/"r6lock.json"),
       design=digest(root/"reeval.json"),menu=digest(root/"allocate.json"),program=digest(ROOT/"src/allocation.py"),
       purpose="Change station counts by layer and add a conditional bridge for tall stations without any bearing-specific tuning. No scoring on retest before the second lock.",
       discovery="Use existing develop 30-site screen only. Shortlist the best new candidate per nominal cost cap (82,86,90,94,100), top by development utility and leading with/no bridge by validation proxy. R5 & R6 locked plans remain controls.",
       qualification="Use new qualify 25-site cohort once. For each observation class, lock a reliability candidate among new rules with upper mean cost <=100% and cost-aware candidate with upper mean cost <=90%. R6 ranking uses strict + all shape endpoints and full area gates. Within 1pp of the best rank use lower mean upper cost, then better worst margin.",
       fixed_comparisons="Report on 60 different, untouched retest layouts, 3 disturbances each. Include the strongest baseline and same-count comparisons. No promotion on retest data.",
       quality="Primary new proportions use the original 24 sampled sites on six extrema per unit. Shell-only and denser supports are labelled sensitivity checks, not new winners."))
    print(len(candidates),"allocation trials")
if __name__=="__main__":save_proposal()
