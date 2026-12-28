"""Regular stop-and-shoot policies. No access to the scoring mesh or layout properties."""
from flights import *

TOP=[(14,5,-43),(12,4,-43),(11,3,-37),(13,6,-48)]
UPPER=[(14,7,0,0),(14,7,.28,0),(12,6.5,.22,-4),(12,8,.22,0),(13,5.5,0,-8)]
# radius, nominal drop, adaptive gain, shallow pitch, pitch gain, second (or None), helical vertical span
LOWER=[(14,13,1,0,1,-53,0),(13,14,1.1,0,.75,-47,0),(12,12,.80,0,0,-45,0),
       (14,15,.60,0,0,-50,0),(13,16,1.05,-1,.5,-48,3),(13,13,1,-3,.45,None,0)]
# height here is relative to takeoff rather than to the mark
BASE=[(13,7.5,-32),(13,5,-22),(12,4.5,-19),(12,6,-25),(14,5.5,-21),(11,5.5,-27)]
BRIDGE=(13,.48,-18)
def make_rule(mode,name,n,tp,up,lo,base,phase=0,bridge=None,gain=1.):
    return dict(id=name,mode=mode,family6="regular",n=n,top=tuple(tp),upper=tuple(up),lower=tuple(lo),base=tuple(base),phase=phase,
                bridge=tuple(bridge) if bridge else None,knowledge=gain)
def custom_plan(k,obs):
    mode=k["mode"];T=obs["T"]
    assert set(obs)==({"T"} if mode=="U" else {"T","H","h"})
    x=clip((T-35)/3.,-5.,10.)
    if mode=="K":
        g=clip(obs["H"]-obs["h"]-6.,-5.,22.)
        r=k.get("knowledge",1.)
    else:g=x;r=0.
    rt,zt,pt=k["top"];r2,b2,a2,p2=k["upper"]
    r3,b3,a3,p3,q3,p4,spiral=k["lower"]
    r4,h4,pb=k["base"];phase=k.get("phase",0)
    more=k.get("bridge") is not None
    d2=clip(b2+a2*x,4.,12.5)
    # r controls how much of the supplied coarse attachment gap is trusted.
    d3=b3+a3*((1-r)*.88*x+r*.8*g)
    d3=max(d2+1.25+spiral/2,min(d3,T-h4-(2.5 if more else 1.)-spiral/2))
    p=clip(p3-q3*r*.42*g,-28.,0.)
    extra=0. if p4 is None else clip(p4-.25*(1-r)*x,-67.,-30.)-p
    turns=[level(rt,zt,pt)+(0.,),level(r2,-d2,p2)+(float(phase),),
           (float(r3),float(r3),-d3+spiral/2.,-d3-spiral/2.,p,p,extra,0.)]
    if more:
        rb,w,pb0=k["bridge"];zc=h4+w*(T-d3-spiral/2-h4)
        turns.append(level(rb,zc-T,pb0)+(float(phase),))
    turns.append(level(r4,h4-T,pb)+(0. if more else float(phase),))
    valid=all(a[3]-b[2]>=.999999 for a,b in zip(turns,turns[1:]))
    assert 12<=k["n"]<=28 and len(turns) in (4,5)
    assert all(7.<=t[0]<=18. and min(t[2],t[3])+T>0 and -80<=t[4]<=0 and -80<=t[4]+t[6]<=0 for t in turns)
    return Route(mode,k["n"],tuple(turns)),valid

def patterns():
    # Matched controls and complementary factorial blocks. Identical menu of geometries in U and K.
    recipes=[(0,1,0,0,0),(0,0,0,0,0)]
    for b in range(len(BASE)):
        for j in range(6):
            recipes.append(((b+j)%4,(2*b+j)%5,j,b,.5 if (b+j)%3==0 else 0.))
    for f in [(0,1,0,1,.5),(0,1,0,2,0),(0,1,0,3,0),(1,1,0,0,.5),(0,1,0,0,.5),(0,3,3,1,0),(0,0,1,2,.5),(2,1,0,2,0),
              (0,0,0,1,0),(1,1,3,2,.5),(2,2,2,2,.5),(1,0,1,3,0),(0,1,4,2,0)]:
        if f not in recipes:recipes.append(f)
    out=[]
    for mode in ("U","K"):
        for j,(top,sec,mid,base,phase) in enumerate(recipes):
            out.append(make_rule(mode,"C"+mode+str(j+1).zfill(2),18,TOP[top],UPPER[sec],LOWER[mid],BASE[base],phase,BRIDGE if mid==5 else None))
    return out
def save_protocol():
    root=ROOT/"rules"
    menu=patterns()
    save(root/"coarse.json",menu)
    save(root/"search_protocol.json",dict(version=1,cohorts=digest(root/"cohorts.json"),coarse_hash=digest(root/"coarse.json"),policy=digest(ROOT/"src/rules6.py"),
       scope="Multi-round improvement separate from the frozen re-evaluation of R5. No manual site-specific views. No use of the final test until selected.",
       generation="Uniform azimuth, static shots. Step 1 explores four turns with optional third double or shallow stepped helix, and five turns with an intermediate single. The base is relative to takeoff; all other primary levels start from T.",
       coarse="Score per-zone area, full gates, protected shaft bands and the same baseline cost. Development and shortlisting can skip six-bound box checks for runtime. Refine in a neighbourhood of the observed leaders using the same development set.",
       validation="Choose once on all 20 validation layouts using both shape and area. Primary ranking = 0.50 * fraction of strict area+shape successes + 0.25 * full area + 0.25 * whole layouts passing all three strict area+shape conditions. Among rules within 1 percentage point of the best rank, choose the smaller mean upper cost, then higher weakest margin. Only rules with both mean motion indices <=100 are eligible. Include U20/K20 baselines as choices.",
       test="Locked U and K against existing reference rules on 60 untouched, diverse synthetic layouts, 3 nuisance conditions each. Report paired clusters and exceptions. No replanning based on that test.",
       score="Primary outcome in final recommendations is the protected area and all digital envelope checks together. Keep all components as occluders. Log the simple area outcome separately.",
       names="A* is the 144-stop reference endpoint cost. U20/K20 use R5 policy recipes. All new candidate names are internal labels only."))
    print(len(menu),"candidate policies")
if __name__=="__main__":save_protocol()
