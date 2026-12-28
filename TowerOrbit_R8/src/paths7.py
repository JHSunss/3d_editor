"""Camera-only interface for R7. No hidden geometry, mask, bearing or count data may enter the policy."""
from flights import *
from allocation import RingRoute
import copy,itertools
R7=ROOT/"rules"
def old(key):
    if key in reference or key in original:return named_rules([key])[0]
    return next(v for v in read(R7/"alloc_lock.json")["test_menu"] if v["id"]==key)
def layer(n,r,z,p,second=None,every=1,start=0,phase=0,span=0,dr=0,gx=0,gh=0,px=0,ph=0,bx=0,replace=False):
    """z is relative to the mark (positive up), except for the last ring which is from takeoff."""
    assert isinstance(n,(int,np.integer))
    d=dict(n=int(n),r=float(r),z=float(z),p=float(p))
    if second is not None:
        assert n%every==0 and 0<=start<every
        d.update(second=float(second),every=int(every),start=int(start))
        if replace:d["replace"]=True
    for k,v in dict(phase=phase,span=span,dr=dr,gx=gx,gh=gh,px=px,ph=ph,bx=bx).items():
        if abs(v)>1.e-10:d[k]=float(v)
    return d

def proposal(name,rings,mode="U",alt=None,threshold=46):
    result=dict(id=name,mode=mode,rings7=rings)
    if alt is not None:result.update(alt=alt,trigger=threshold)
    return result
def regular(rule,obs):
    k=rule["mode"];T=obs["T"]
    assert set(obs)==({"T"} if k=="U" else {"T","H","h"})
    assert k in ("U","K")
    observe(T,obs.get("H"),obs.get("h"))
    bank=rule["alt"] if "alt" in rule and T>=rule["trigger"] else rule["rings7"]
    assert 3<=len(bank)<=5
    x=clip((T-35.)/3.,-5.,10.)
    g=clip(obs["H"]-obs["h"]-6.,-5.,22.) if k=="K" else 0.
    turns=[];counts=[];cap=T+15
    for i,b in enumerate(bank):
        assert k=="K" or not (b.get("gh") or b.get("ph"))
        n=b["n"];r=b["r"];dr=b.get("dr",0.);span=b.get("span",0.)
        last=(i==len(bank)-1)
        if last:
            z=b["z"];assert span==0.
        elif "blend" in b:
            # Legal only when there is room between the preceding ring and the base.
            z=bank[-1]["z"]+b["blend"]*(cap-bank[-1]["z"])
        else:
            z=T+b["z"]+b.get("gx",0.)*x+b.get("gh",0.)*g
            if b.get("fit") or i==len(bank)-2:
                # Model 1.25m from the preceding full sweep and >=1m from the base as an ordering condition.
                reserve=3. if i+2<len(bank) else 1.
                z=min(cap-1.25-span/2,max(z,bank[-1]["z"]+reserve+span/2))
        p=clip(b["p"]+b.get("px",0.)*x+b.get("ph",0.)*g,-78.,0.)
        every=b.get("every",0)
        second=clip(b["second"]+b.get("bx",0.)*x,-78.,0.) if every else p
        assert type(n)==int and 8<=n<=40 and 8<=r-abs(dr)/2 and r+abs(dr)/2<=17.5
        assert not every or (n%every==0 and 0<=b.get("start",0)<every and abs(second-p)>.1)
        assert 0<=span<=25 and (not last or z>=4.5)
        assert 0<z-span/2
        if every and not b.get("replace"):assert second<p
        turns.append((r-dr/2,r+dr/2,z-T+span/2,z-T-span/2,p,p,second-p,b.get("phase",0.),every,b.get("start",0),int(b.get("replace",False))))
        counts.append(n);cap=z-span/2
    valid=all(a[3]-b[2]>=.999999 for a,b in zip(turns,turns[1:]))
    return RingRoute(k,tuple(counts),tuple(turns)),valid

def baseline():
    return [layer(16,14,5,-43),layer(20,14,-7,0),layer(22,14,-13,0,-53,gx=-.88,bx=-.25),layer(24,14,7.5,-28)]
def copyrule(obj,key,**kwargs):
    a=copy.deepcopy(obj);a.update(kwargs,id=key);return a
def control_rules():
    plain=baseline()
    menu=[old(k) for k in ["A","MixU","MixK","U20","R6U"]]
    for stride in (4,2,1):
        for start in ([0,1] if stride==2 else [0]):
            b=baseline();b[1]=layer(20,14,-7,0,-45,every=stride,start=start)
            id0="Plus"+str(20//stride)+("B" if start else "")
            menu.append(proposal(id0,b))
            if not start:menu.append(proposal(id0+"H",baseline(),alt=b))
    for stride in [4,2]:
        b=baseline();b[1]=layer(20,14,-7,0,-45,every=stride,replace=True)
        menu.append(proposal("Swap"+str(20//stride),b))
    for i,phase in enumerate([.25,.5,-.5]):
        b=baseline();b[1]["phase"]=b[3]["phase"]=phase
        menu.append(proposal(["Qtr","Half","HalfBack"][i],b))
    for label,span,dr in [("Step3",4,0),("Ramp3",6,-3),("Cascade",6,2)]:
        b=baseline();b[2].update(span=span,dr=dr)
        if label=="Cascade":
            b[0].update(span=4,dr=-2);b[1].update(span=3,dr=2)
        menu.append(proposal(label,b))
    # Equal exposure controls, downwards second shot. Complementary bottom pitch first when repeated.
    for n,counts,pattern in [(72,[14,16,18,24],[0,2,1,4]),(64,[12,16,16,20],[3,1,1,5]),(56,[10,12,14,20],[5,1,1,1])]:
        a,b,c,d=counts;i,j,t,l=pattern
        rings=[layer(a,14,5,-43,-62 if i else None,every=i or 1),
          layer(b,14,-7,0,-45,every=j),layer(c,14,-13,0,-53,every=t,gx=-.88,bx=-.25),
          layer(d,14,7.5,0,-28,every=l)]
        # For a partial bottom series keep all original -28 deg base shots, with periodic -49 as a control.
        if l>1:rings[-1]=layer(d,14,7.5,-28,-49,every=l)
        rule=proposal("N"+str(n),rings)
        v,_=regular(rule,observe(45.))
        assert v.count==n and v.photos==104
        menu.append(rule)
    return menu

def preflight():
    keys=control_rules()
    save(R7/"controls.json",keys)
    ref=read(DATA0/"retest.json")
    ledger=[]
    for spec in ref:
        c=spec["config"]
        for i,p in enumerate(spec["poses"]):
            T=c["H"]+c["tip"]+p["gap"]-p["delta"]
            schemes,info=flights(keys,T,**spec["prior"])
            for name,obj in info.items():
                a=obj["info"]
                ledger.append(dict(site=c["id"],case=i+1,T=T,key=name,n=a["stops"],photos=a["photos"],
                            distance=a["length"],dwell=a["add_time"],q05=a["root_pct"],q10=a["linear_pct"]))
    table(OUT/"energy_preflight.csv",ledger)
    for code in keys:
        d=[q for q in ledger if q["key"]==code["id"]]
        print(code["id"],d[0]["n"],d[0]["photos"],*[round(float(np.mean([v[id] for v in d])),2) for id in ["q05","q10","distance"]])

DATA0=ROOT/"data"
if __name__=="__main__":preflight()
