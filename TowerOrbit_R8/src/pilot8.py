"""Evaluate families of high sweeps against the known R7 support failure. Development only."""
from screen7 import *
from paths7 import layer,proposal,copyrule,baseline
import itertools,copy
def historical(names):
    bank={x["id"]:x for x in read(RULES/"freeze7.json")["menu"]}
    return [bank[x] for x in names]
def ctrl():
    return historical(["MixU","R7U","R7K","Plus10","Swap10","A"])
def bottom(n=28,r=15,z=7.5,p=-27,phase=-.5):return layer(n,r,z,p,phase=phase)
def core(n=24,r=14,z=-13,p=0,sec=-49,span=10,dr=-2,gx=-.88,phase=0,every=1,start=0):
    return layer(n,r,z,p,sec,span=span,dr=dr,gx=gx,bx=-.25,phase=phase,every=every,start=start)
def viability(menu,upper=94.,lo=25.,hi=69.):
    accepted=[];data=[]
    for q in menu:
        key=q["id"];measures=[]
        for T in (lo,35.,47.,hi):
            H=T-5;h=H*.75
            a=flights([q],T,H,h)[1][key]
            if not a["ordered"]:break
            measures.append(a["info"])
        if len(measures)<4:continue
        avg=sum(v["cost"] for v in measures)/4
        if avg>upper:continue
        accepted.append(q)
        data.append(dict(key=key,rings=len(q["rings7"]),stops=measures[0]["stops"],photos=measures[0]["photos"],
            cheap=min(x["cost"] for x in measures),peak=max(x["cost"] for x in measures),avg=avg))
    return accepted,data

def make():
    # Physical centres are shared across pitch and stop allocations.
    menu=[];seen=set()
    def add(family,layers):
        h=json.dumps(layers,sort_keys=True)
        if h in seen:return
        seen.add(h);menu.append(proposal("P8"+family+str(len(menu)).zfill(5),layers))
    tips=[]
    for n,r,z,span,dr in [(16,14,3,8,-2),(18,14,3,8,-3),(16,12,2,6,0),(14,11,2,4,0),
                            (16,12,0,6,-2),(16,13,-1,6,-2),(18,14,-2,4,0),(20,14,-3,0,0),
                            (20,13,-4,4,0),(20,13,-5,2,-2),(20,13,0,10,0),(18,13,1,12,-2),
                            (20,13,-1,10,0),(20,12,-2,8,0),(20,12,-3,6,0)]:
        for p in ([-40,-32,-25,-19] if z>0 else [-30,-24,-18,-12,-6]):
            tips.append(layer(n,r,z,p,span=span,dr=dr))
        if z<1:
            for p in [-5,-12,-18]:
                for each in [1,2]:tips.append(layer(n,r,z,p,-44,every=each,span=span,dr=dr))
    middles=[core(28,14,-13,span=12,dr=-4),core(24,14,-13,span=10),core(24,14,-11,span=8),
              core(24,14,-10,span=6),core(24,14,-9,span=4),core(24,14,-8,span=0),
              core(24,14,-10,span=10,dr=0),core(26,14,-12,span=8,dr=0),core(26,14,-14,span=8,dr=0),
              core(24,13,-11,span=6,dr=0,phase=.5),core(24,13,-13,span=4,dr=0),core(24,13,-15,span=4,dr=-2)]
    for tip,mid in itertools.product(tips,middles):
        add("T",[tip,mid,bottom()])
    top4=[layer(n,r,z,p,span=sp) for n,r,z,sp in [(12,10,3,2),(14,11,3,4),(14,12,3,4),(16,13,4,6),(16,14,5,0)] for p in [-44,-38,-33]]
    side4=[layer(n,r,z,p,span=sp) for n,r,z,sp in [(16,9,-5,0),(16,10,-6,2),(18,11,-5.5,2),(18,12,-6,0),(20,12,-6.5,2),(20,14,-7,0),(18,13,-6,4),(18,12,-5,4)] for p in [0,-5,-11,-16]]
    mid4=[core(20,13,-13,span=4),core(22,14,-13,span=6),core(20,14,-14,span=6,dr=0),core(22,13,-14,span=2,dr=0)]
    for a,b,c in itertools.product(top4,side4,mid4):
        add("F",[a,b,c,bottom(24)])
    picked,budget=viability(menu,93.5)
    print("pilot",len(menu),len(picked),flush=True)
    save(RULES/"pilot8.json",dict(menu=ctrl()+picked,direct="BlockR re-use for learning only",test="three and four sweeps; per-camera ray test, 768 external support, 384 from other zones, no graph or box in this pass"))
    table(OUT/"pilot8_budget.csv",budget)
def subset8(a,quota=384,boost=768):
    z=a["z"]
    ix=[]
    for k in range(7):
        pts=np.flatnonzero((a["first"]>=1)&(a["first"]<=2048)&a["macro"]&(z==k))
        n=min(len(pts),boost if k==4 else quota)
        if n>0:ix.extend(pts[((np.arange(n)+.5)*len(pts)/n).astype("i4")])
    return {"draw":tuple(np.ascontiguousarray(a[k][ix]) for k in ("P","N","face","z","u"))}
def reduced(m,tri,base,test,menu):
    H,t,ix,st,spec,C=prepare7(tri,base,test,menu)
    P,N,idx,z,u=base["draw"]
    count,band=count_regions(st,z,np.clip((P[:,2]*8./m["steel"]).astype("i4"),0,7))
    frac=100.*count/np.maximum(np.bincount(z,minlength=7),1)[None,:,None]
    margin=np.minimum(frac[:,:,0]-80,frac[:,:,1]-60)
    # Full graph and equipment envelope are evaluated after shortlist.
    out=[]
    for i,(name,meta) in enumerate(spec.items()):
        r=meta["info"]
        row=dict(site=m["id"],case=test["case"],key=name,T=test["pose"]["T"],energy=r["cost"],order=int(meta["ordered"]),
                 length=r["length"],stops=r["stops"],photos=r["photos"],gate=int(min(margin[i])>=0 and meta["ordered"]),gap=margin[i].min())
        row.update({"G_"+v:frac[i,j,0] for j,v in enumerate(ZONES)})
        row.update({"D_"+v:frac[i,j,1] for j,v in enumerate(ZONES)})
        out.append(row)
    return out
def probe(label,menu=None,n=12,quota=384,boost=768):
    if menu is None:menu=read(RULES/(label+".json"))["menu"]
    dest=CACHE/"pilots"/label;dest.mkdir(exist_ok=True,parents=True)
    tick=time.monotonic();bank=tasks("archive")[:3]
    m=scene("archive","BlockR");tri=geometry(m)
    todo=[];data=[]
    for task in bank:
        a=load("archive",task,m);base=subset8(a,quota,boost)
        tests=poses_for("archive",m,{},task)
        for test in tests:todo.append((base,test))
    todo=todo[:n]
    for j,(base,test) in enumerate(todo):
        p=dest/(test["case"]+".csv")
        if not p.exists():
            log=reduced(m,tri,base,test,menu)
            table(p,log)
        data.append(pd.read_csv(p))
        print(label,j+1,len(todo),test["case"],len(data[-1]),round(time.monotonic()-tick,2),flush=True)
    df=pd.concat(data,ignore_index=True);assert len(df)==len(todo)*len(menu)
    df.to_csv(OUT/(label+"_archive.csv"),index=False,encoding="utf-8-sig")
    post(df,label)
def post(df,label):
    t=df.groupby("key").agg(n=("key","size"),success=("gate","sum"),min_gap=("gap","min"),energy=("energy","mean"),peak=("energy","max"),
             low_s=("G_support","min"),mean_s=("G_support","mean"),low_d=("G_device","min"),low_t=("G_crown","min"),low_b=("G_shaft","min"),
             low_c=("D_cable","min"),length=("length","mean"),stops=("stops","mean"),photos=("photos","mean")).reset_index()
    t=t.sort_values(["success","min_gap","energy"],ascending=[False,False,True]);t.to_csv(OUT/(label+"_archive_rank.csv"),index=False,encoding="utf-8-sig")
    print(t.iloc[:5].round(2).to_string(index=False),flush=True)
    print(t[t.energy<=85].iloc[:5].round(2).to_string(index=False),flush=True)
    return t
if __name__=="__main__":
    if not (RULES/"pilot8.json").exists():make()
    probe("pilot8")
