"""R6 numerical planner: observations only. Independent of model names and any scene tags."""
from trajectory import *
from dataclasses import dataclass
locked=read(ROOT/"rules/locked.json")
clip=lambda x,a,b:max(a,min(b,x))
def rnd2(x):return 2.*math.floor(x*.5+.5)
reference={"A":A,"Y85":Route("Y85",26,(level(10,0,-31),level(11,-9,-18),level(8,-15,-45),level(16,-17,-55)))}
original={v["id"]:v for v in locked["rules"]}
def observe(T,H=None,h=None):
    if not math.isfinite(T) or T<10 or T>85:raise ValueError("T outside test envelope")
    if H is None and h is None:return {"T":T}
    if H is None or h is None or not (10.<=H and 2<=h<=H+.5):raise ValueError("bad prior")
    return {"T":T,"H":H,"h":h}
def plan(rule,obs):
    name=rule["id"];mode=rule.get("mode","U");T=obs["T"]
    assert set(obs)==({"T"} if mode=="U" else {"T","H","h"})
    if "rings7" in rule:
        from paths7 import regular
        route,order=regular(rule,obs)
        if rule.get("contrast"):
            from contrasts7 import stripped
            return stripped(route,rule["contrast"]),order
        return route,order
    if name in reference:return reference[name],True
    if name=="Kbuffer":
        u,_=plan(original["U20"],observe(T))
        k,_=plan(original["K20"],obs)
        w=clip((obs["H"]-obs["h"]-6.)/8.,0.,1.)
        moves=tuple(tuple((1.-w)*a+w*b for a,b in zip(t,v)) for t,v in zip(u.turns,k.turns))
        return Route("K",20,moves),all(moves[i][2]-moves[i+1][2]>=.999999 for i in range(3))
    if rule.get("family6")=="allocation":
        from allocation import allocated
        return allocated(rule,obs)
    if "family6" in rule:
        from rules6 import custom_plan
        return custom_plan(rule,obs)
    pp=dict(topR=14,topZ=5,topP=-43,r2=13,z2=9,p2=0,r3=13,z3=14,p3=-2,p4=-56,baseR=13,baseZ=7.5,baseP=-32,g2=0,g3=0,gp=0,join=0)
    pp.update(rule.get("policy",{}))
    idx=clip((T-35.)/3.,-5.,10.) if mode=="U" else clip(obs["H"]-obs["h"]-6.,-5.,22.)
    d2=clip(pp["z2"]+pp["g2"]*idx,4.,12.5)
    d3=max(d2+1.25,min(pp["z3"]+pp["g3"]*idx,T-pp["baseZ"]-1))
    if not pp["g3"]:d3=pp["z3"]
    pitch=clip(pp["p3"]-pp["gp"]*idx,-31.,0.)
    extra=clip(pp["p4"]+pp["join"]*idx,-67.,-38.)
    turns=(level(pp["topR"],pp["topZ"],pp["topP"]),level(pp["r2"],-d2,pp["p2"]),
           level(pp["r3"],-d3,pitch,extra-pitch),level(pp["baseR"],pp["baseZ"]-T,pp["baseP"]))
    return Route(mode,rule["n"],turns),all(turns[i][2]-turns[i+1][2]>=.999999 for i in range(3))
def named_rules(keys):
    out=[]
    for k in keys:
        if type(k)==dict:out.append(k)
        elif k in original:out.append(original[k])
        elif k in reference:out.append(dict(id=k,mode="U"))
        elif k=="Kbuffer":out.append(dict(id=k,mode="K"))
        else:raise ValueError(k)
    return out
def flights(candidates,T,H,h):
    routes={};spec={}
    for k in named_rules(candidates):
        name=k["id"]
        obs=observe(T,H,h) if k["mode"]=="K" else observe(T)
        move,ordered=plan(k,obs)
        assert name not in routes
        routes[name]=move
        spec[name]=dict(request=obs,ordered=ordered,route=move,info=desc(move),mode=k["mode"])
    return routes,spec
