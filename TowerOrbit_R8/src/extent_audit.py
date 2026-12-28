"""Post-diagnostic controls for layered equipment caps. Published six-end test stays fixed.
External points are determined against their own equipment geometry, independent of flights.
A hidden side remains a failure even if zero exterior points can be sampled."""
from evaluate import *
import itertools
from collections import Counter
@njit(cache=True)
def accessible(v,f,h,order,b,P,N,idx,rays):
    ok=np.zeros(len(P),np.uint8)
    end=np.empty(3)
    for i in range(len(P)):
        for k in range(len(rays)):
            x,y,z=rays[k]
            if abs(x*N[i,0]+y*N[i,1]+z*N[i,2])<.2:continue
            end[0]=P[i,0]+5.*x;end[1]=P[i,1]+5.*y;end[2]=P[i,2]+5.*z
            if clear_segment(v,f,h,order,b,P[i],end,idx[i]):
                ok[i]=1;break
    return ok

def item_pool(m,p,banks,fac,bank,seed):
    i=p["i"];ix=item_faces(m,i)
    center=np.array(p["center"]);axes=np.array(p["axis"])[np.argsort(p["size"],kind="stable")]
    lo,hi=item_bounds(m,ix,center,axes)
    a,xyz=triangle_stats(m["V"],m["F"],ix)
    order=np.lexsort((xyz[:,4],xyz[:,3],xyz[:,5],xyz[:,1],xyz[:,0],xyz[:,2]))
    weights=a[order]*fac[ix[order]]
    ok=weights>1.e-14
    tab={(3,"macro"):(ix[order][ok],np.cumsum(weights[ok]))}
    P,N,face,z,u=pick(m,tab,3,"macro",seed+120138,CANDIDATES)
    live=shadow_mask(P,N,face,u,[g for g in banks if g["i"]==i],bank)
    local=(P-center)@axes.T
    live&=((local>=lo-.002)&(local<=hi+.002)).all(1)
    side=np.stack([live&(abs(local[:,k]-goal)<=EPS_M+1e-9) for k in range(3) for goal in (lo[k],hi[k])])
    rays=np.array([unit(ax) for ax in itertools.product((-1.,0.,1.),repeat=3) if np.any(ax)])@axes
    v=m["V"];f=m["F"][ix]
    order=np.argsort(ix);converted=order[np.searchsorted(ix[order],face)].astype("i4")
    assert np.array_equal(ix[converted],face)
    external=accessible(v,f,*tree_for(v,f),P,N,converted,np.ascontiguousarray(rays))>0
    return P,N,face,side,external

def assembly_test(m,seed,banks,fac,bank):
    chunks=[];meta=[];metrics=[];n=0
    modes=[("raw24",24,False),("shell24",24,True),("shell96",96,True)]
    maps={k:np.full((len(m["pieces"]),6,c),-1,"i4") for k,c,ext in modes}
    for j,p in enumerate(m["pieces"]):
        P,N,face,side,ex=item_pool(m,p,banks,fac,bank,seed)
        for k,on in enumerate(side):
            ids=np.flatnonzero(on);external=np.flatnonzero(on&ex)
            metrics.append(dict(site=m["id"],seed=seed,kind=p["shape"],unit=m["ids"][p["i"]],side=k,
                     points=len(ids),self_exterior=len(external),hidden_pct=100*(1-len(external)/max(1,len(ids)))))
            for name,c,outer in modes:
                samples=external if outer else ids
                if len(samples)>c:samples=samples[((np.arange(c)+.5)*len(samples)/c).astype(int)]
                maps[name][j,k,:len(samples)]=samples+n
        chunks.append((P,N,face));n+=len(P)
        meta.append((p["i"],p["shape"]))
    used=np.zeros(n,bool)
    for arr in maps.values():used[arr[arr>=0]]=True
    d=(np.cumsum(used)-1).astype('i4')
    for arr in maps.values():arr[arr>=0]=d[arr[arr>=0]]
    P,N,f=[np.ascontiguousarray(np.concatenate(z)[used]) for z in zip(*chunks)]
    return dict(draw=(P,N,f,np.full(len(P),3,'i4'),m["own"][f])),maps,meta,metrics

def audit(group,mixed=False):
    assert group in ("archive","library","anchors","detail_new","prospective","retest")
    locked=read(RULES/"r6lock.json")
    choices=named_rules(["A","D20","U20","K20"])+locked["rules"]
    if group=="prospective":choices=named_rules(DEFAULT)+locked["rules"]+locked["extras"]
    if group=="retest":choices=read(RULES/"alloc_lock.json")["test_menu"]
    if mixed:
        assert group=="archive"
        choices=read(RULES/"alloc_lock.json")["planner"]
    gid="library" if group=="anchors" else group
    jobs=tasks(gid)
    if group=="anchors":jobs=[dict(name=k,seed=s) for k in ["S11","S12"] for s in [971203,402721,801026]]
    if group=="library":jobs=[q for q in jobs if q["name"] in ("S01","S02","S11","S12")]
    if group in ["detail_new","prospective","retest"]:
        sd=read(DATA/(group+".json"));options={a["config"]["id"]:a for a in sd}
    else:options={}
    originals="test_"+group if group in ("prospective","retest") else group
    if mixed:originals="mix_archive"
    from_csv=OUT/(originals+"_units.csv")
    if not from_csv.exists():raise FileNotFoundError(from_csv)
    truth={(r["site"],r["case"],r["plan"],r["unit"]):int(r["sides"]) for r in rows(from_csv)}
    met=[];units=[];cases=[];old=None;checked=0;tic=time.monotonic()
    for job in jobs:
        if (ROOT/"pause.flag").exists():raise SystemExit("paused")
        if job["name"]!=old:
            if old is not None:del m,tri,banks,fac,bank
            old=job["name"];gc.collect()
            m=scene(gid,old);tri=geometry(m)
            banks=annotate(m);fac,bank=allocate(m,banks)
        base,slots,items,info=assembly_test(m,job["seed"],banks,fac,bank)
        met+=info
        for t in poses_for(group,m,options.get(m["id"],{}),job):
            H,t0,idx,states,routing,C=setup(tri,base,t,choices)
            for j,k0 in enumerate(routing):
                for label,ids in slots.items():
                    counts,seen=supported_sides(base["draw"][0],ids,states[j]==4,.02)
                    num=seen.sum(1)
                    rec=dict(site=m["id"],seed=job["seed"],case=t["case"],plan=k0,version=label)
                    cases.append(dict(rec,boxes=len(num),complete=int((num==6).sum()),all_boxes=bool((num==6).all()),
                           sides=int(num.sum()),max_sides=6*len(num),minsides=num.min(),no_target=int(((ids>=0).sum(2)<2).sum())))
                    for a,(it,kind) in enumerate(items):
                        item=m["ids"][it]
                        u=dict(rec,unit=item,kind=kind,sides=int(num[a]))
                        for kk in range(6):
                            u["c"+str(kk)]=int(counts[a,kk]);u["ok"+str(kk)]=int(seen[a,kk])
                        if label=="raw24" and (m["id"],t["case"],k0,item) in truth:
                            assert u["sides"]==truth[m["id"],t["case"],k0,item],u
                            checked+=1
                        units.append(u)
            del H
        print(group,m["id"],job["seed"],len(base["draw"][0]),checked,round(time.monotonic()-tic,1),flush=True)
    dest="mix_archive" if mixed else group
    table(OUT/(dest+"_extents.csv"),cases);table(OUT/(dest+"_extents_units.csv"),units)
    table(OUT/(dest+"_extents_sampling.csv"),met)
    save(REPORT/(dest+"_extents.json"),dict(checks=checked,versions=list(slots),records=len(cases),observed=len(units)))
if __name__=="__main__":
    for g in sys.argv[1:]:
        if g=="mix_archive":audit("archive",True)
        else:audit(g)
