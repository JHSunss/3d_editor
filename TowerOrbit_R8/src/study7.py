"""Paired R7 evaluator. Planner consumes observable fields only. Geometry and error injected by the assessor."""
from evaluate import *
from paths7 import regular,old
from extent_audit import item_pool
from assembly import item_bounds,item_faces
import datetime,platform
from collections import Counter
import os,sys,hashlib
THREADS=int(os.getenv("ORBIT_WORKERS","5"))

def witness_set(m,banks,fac,bank,seed):
    # Align both the R6 frozen and the exterior-only checks to one union of true witnesses.
    samples=[];items=[];all_slots=[];n=0
    for p in m["pieces"]:
        i=p["i"];axes=np.array(p["axis"])[np.argsort(p["size"],kind="stable")]
        lo,hi=item_bounds(m,item_faces(m,i),np.asarray(p["center"]),axes)
        P,N,f,side,ex=item_pool(m,p,banks,fac,bank,seed)
        items.append(dict(key=m["ids"][i],index=i,kind=p["shape"],size=hi-lo))
        slot=np.full((2,6,24),-1,dtype="i4")
        for j,side0 in enumerate(side):
            for site,live in enumerate((side0,side0&ex)):
                opts=np.flatnonzero(live)
                if len(opts)>24:opts=opts[((np.arange(24)+.5)*len(opts)/24).astype("i4")]
                slot[site,j,:len(opts)]=n+opts
        all_slots.append(slot)
        samples.append((P,N,f));n+=len(P)
    slots=np.ascontiguousarray(np.stack(all_slots,axis=1))
    used=np.zeros(n,bool);used[slots[slots>=0]]=True
    convert=(np.cumsum(used)-1).astype("i4");slots[slots>=0]=convert[slots[slots>=0]]
    P,N,idx=[np.ascontiguousarray(np.concatenate(v)[used]) for v in zip(*samples)]
    return dict(items=items,P=P,N=N,face=idx,u=m["own"][idx],slots=slots[1],rawslots=slots[0],eps=EPS_M)

def panels(group,task,m,tri,probes=2048,with_shape=True,ext_seed=None,mask_profiles=False):
    if not location(group,task,probes).exists():
        generate_targets(group,task,m,tri,probes)
    a=load(group,task,m,probes)
    ext=None
    if with_shape:
        groups=annotate(m)
        ext=witness_set(m,groups,*allocate(m,groups),ext_seed or task["seed"])
    return attach(m,a,ext,["macro"],[probes,512] if mask_profiles else [probes])

@njit(parallel=True,cache=True)
def shared_rays(V,F,h,order,b,P,N,idx,C,R1,R2,two,bounds,K,dist,marginal,cosmin):
    # One physical ray per distinct optical centre. Individual exposures retain their identities.
    seen=np.zeros((len(P),len(C)),np.uint8)
    for i in prange(len(P)):
        for w in range(len(bounds)-1):
            t=bounds[w]
            x=P[i,0]-C[t,0];y=P[i,1]-C[t,1];z=P[i,2]-C[t,2]
            co=abs(x*N[i,0]+y*N[i,1]+z*N[i,2])/math.sqrt(x*x+y*y+z*z)
            if co<cosmin:continue
            live=False
            for k in range(t,bounds[w+1]):
                bits=0
                if inframe(x,y,z,R1[k],K,dist,marginal):bits=1
                if two[k] and inframe(x,y,z,R2[k],K,dist,marginal):bits+=2
                if bits!=0:
                    if not live:
                        if not clear_segment(V,F,h,order,b,P[i],C[k],idx[i]):break
                        live=True
                    seen[i,k]=bits
    return seen

def intersect7(tri,draw,mark,start,pitch,routes,raw=False):
    t0,ii=view_index(list(routes.values()))
    t,reverse=np.unique(t0,axis=0,return_inverse=True)
    seq=np.r_[reverse,-1][ii].astype("i4")
    t=np.ascontiguousarray(t)
    C,x,y,two=place(t,mark,start,pitch)
    split=np.r_[0,np.flatnonzero(np.any(t[1:,:3]!=t[:-1,:3],axis=1))+1,len(t)].astype("i4")
    H=shared_rays(*tri,*draw[:3],C,x,y,two,split,K,DIST,.02,.25)
    if raw:return H,t,seq,C,x,y
    return C,seq,H,t

def prepare7(tri,base,test,menu):
    v=test["pose"]
    routes,info=flights(menu,v["T"],test["H"],test["h"])
    mark=np.array([v["offset"]*math.cos(math.radians(v["bearing"])),v["offset"]*math.sin(math.radians(v["bearing"])),v["T"]+v["delta"]])
    C,idx,H,t=intersect7(tri,base["draw"],mark,v["start"],v["pitchErr"],routes)
    P,N,face,z,unit=base["draw"]
    states=states6(P,N,z,C,idx,H,Z_MM)
    return H,t,idx,states,info,C

def additional(row,route):
    """Angle and transition diagnostics. Never fed back to per-site placement."""
    b=generate(route);xyz=relative_positions(b)
    dif=np.diff(np.vstack([np.zeros(3),xyz]),axis=0)
    step=np.linalg.norm(dif,axis=1)
    ns=getattr(route,"counts",[route.n]*len(route.turns))
    cut=np.r_[0,np.cumsum(ns)]
    time2=np.histogram(np.flatnonzero(b[:,3]!=b[:,4]),cut)[0]
    Z=np.minimum(xyz[:-1,2],xyz[1:,2])
    xy=xyz[:,:2]
    reach=xy[1:]-xy[:-1]
    between=np.clip(-(reach*xy[:-1]).sum(1)/np.maximum((reach*reach).sum(1),1e-8),0.,1.)
    radii=np.linalg.norm(xy[:-1]+reach*between[:,None],axis=1)
    row.update(counts="/".join(map(str,ns)),second_counts="/".join(map(str,time2)),turns=len(ns),
        fixed2=sum(time2),max_step=step[1:].max(),move_up=np.maximum(dif[:,2],0).sum(),move_down=np.maximum(-dif[:,2],0).sum(),
        mark_entry=step[0],sweep_min_radius=radii.min(),raw_angle_change=abs(np.diff(b[:,3])).sum())
    assert sum(time2)==row["photos"]-row["stops"]
    return row

def results7(group,m,test,base,ev,units=True,bands=True):
    cases,by_item,heights=scoring(group,m,test,base,ev,units,bands)
    H,t,idx,states,info,C=ev
    ext=base["extent"]
    extra={}
    for j,key in enumerate(info):
        if ext is None:continue
        D=states[j,base["split"]:]>=4
        counts,ok=supported_sides(ext["P"],ext["rawslots"],D,.02)
        extra[key]=(int(np.sum(ok.all(1))),int(np.sum(ok)))
    for row in cases:
        key=row["plan"];additional(row,info[key]["route"])
        row.update(usable_area=bool(row["complete"]),primary=bool(row["shape_all"]))
        if ext is not None:
            row.update(raw_full_boxes=extra[key][0],raw_sides=extra[key][1],legacy=bool(row["strict"] and extra[key][0]==len(ext["items"])))
        row["over85"]=max(row["sqrt"],row["linear"])>85+1e-8
        row["over100"]=max(row["sqrt"],row["linear"])>100+1e-8
        row["primary_reason"]="|".join(s for s in [row["failed"],"graph" if not row["connected"] else "",
                       "order" if not row["ordered"] else "","bands" if row["shaft_min"]<60 or row["shaft_sparse"] else "",
                       "box" if ext is not None and not row["shell_all"] else ""] if s)
        if ext is not None:assert row["primary"]==bool(not row["primary_reason"])
    return cases,by_item,heights

def entries(g):
    if g=="archive":return {}
    if g=="library":return {c["id"]:dict(config=c) for c in read(DATA/"layout_plan.json")}
    return {s["config"]["id"]:s for s in read(DATA/(g+".json"))}

def runtable(group,menu,label=None,lo=0,hi=None,units=True,bands=True,secondary=False,probes=2048,redraw=False,force=False,subset_names=None):
    if label is None:label=group
    menu=named_rules(menu)
    assert len({v["id"] for v in menu})==len(menu)
    jobs=tasks(group);lookup=entries(group);tick=time.monotonic()
    work=CACHE/"scores"/label;work.mkdir(parents=True,exist_ok=True)
    signature=dict(group=group,rules=menu,redraw=redraw,secondary=secondary,probes=probes,units=units,bands=bands)
    stamp=hashlib.sha256(json.dumps(signature,sort_keys=True).encode()).hexdigest()
    tx=work/"design.json"
    if tx.exists() and read(tx)["hash"]!=stamp:raise ValueError("Use a new label for a changed design")
    save(tx,{"hash":stamp,"inputs":signature})
    total=0;oldname=None
    for i,job in enumerate(jobs):
        if i<lo or (hi is not None and i>=hi):continue
        if subset_names is not None and job["name"] not in subset_names:continue
        if (ROOT/"pause.flag").exists():raise SystemExit("Paused at model boundary")
        prefix=work/("%04d"%i)
        if prefix.with_suffix(".ok").exists() and not force:continue
        name=job["name"]
        if oldname!=name:
            if oldname is not None:del m,tri
            gc.collect();m=scene(group,name);tri=geometry(m);oldname=name
        spec=lookup.get(name,{})
        task=dict(job,n=4096,seed=job["seed"]+8729453) if redraw else job
        base=panels(group,task,m,tri,probes,True,job["seed"],secondary)
        sets=poses_for(group,m,spec,job)
        logs=[];unit_rows=[];band_rows=[]
        for test in sets:
            ev=prepare7(tri,base,test,menu)
            cases,bb,cc=results7(group,m,test,base,ev,units,bands)
            logs+=cases;unit_rows+=bb;band_rows+=cc
            del ev
        for code,data in [("cases",logs),("units",unit_rows),("bands",band_rows),("panels",base["inventory"])]:
            if data:table(Path(str(prefix)+"_"+code+".csv"),data)
        total+=len(logs);del base
        prefix.with_suffix(".ok").write_text(stamp,encoding="utf-8")
        print(label,i+1,len(jobs),job["name"],"cases",len(logs),"elapsed",round(time.monotonic()-tick,2),flush=True)
    for kind in ["cases","units","bands","panels"]:
        files=sorted(work.glob("*_"+kind+".csv"))
        if not files:continue
        dest=OUT/(label+"_"+kind+".csv");tmp=dest.with_suffix(".tmp")
        with tmp.open("w",encoding="utf-8-sig",newline="") as out:
            writer=None
            for fn in files:
                with fn.open(encoding="utf-8-sig",newline="") as fp:
                    rdr=csv.DictReader(fp)
                    if writer is None:writer=csv.DictWriter(out,fieldnames=rdr.fieldnames);writer.writeheader()
                    assert rdr.fieldnames==writer.fieldnames
                    writer.writerows(rdr)
        tmp.replace(dest)
    print(label,"complete",total,round(time.monotonic()-tick,1),flush=True)
if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("group");parser.add_argument("menu");parser.add_argument("label")
    parser.add_argument("--start",type=int,default=0);parser.add_argument("--stop",type=int)
    parser.add_argument("--no-units",action="store_true");parser.add_argument("--no-bands",action="store_true")
    parser.add_argument("--secondary",action="store_true");parser.add_argument("--redraw",action="store_true")
    a=parser.parse_args()
    choices=read(RULES/(a.menu+".json"))
    if isinstance(choices,dict):choices=choices["menu"]
    runtable(a.group,choices,a.label,a.start,a.stop,not a.no_units,not a.no_bands,a.secondary,redraw=a.redraw)
