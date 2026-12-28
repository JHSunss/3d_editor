"""Paired area and shape tests. All gates are explicit, outputs include failed cases."""
from cache6 import *
from extent import *
from flights import *
from quality import *
from extent import boxes as extent_check
from cache6 import generate as generate_targets
import csv
from functools import lru_cache
DEFAULT=("A","D20","U20","K20","U18","K18")

@njit(parallel=True,cache=True)
def states6(P,N,z,C,indices,H,width):
    nmax=indices.shape[1];nr=len(indices);np0=len(P)
    output=np.empty((nr,np0),np.uint8)
    for chunk in prange((np0+191)//192):
        xy=np.empty((2,nmax,4),np.float64)
        counts=np.empty(2,np.int32);resolved=np.empty(2,np.int32)
        for j in range(chunk*192,min(np0,(chunk+1)*192)):
            mm=width[z[j]]
            for i in range(nr):
                counts[0]=counts[1]=resolved[0]=resolved[1]=0
                for ix in indices[i]:
                    if ix<0:break
                    if H[j,ix]==0:continue
                    x,y,t,d,co=polar(P[j],N[j],C[ix])
                    side=int(co<0.);k=counts[side]
                    xy[side,k,0]=x;xy[side,k,1]=y;xy[side,k,2]=t;xy[side,k,3]=d
                    counts[side]+=1
                    if 2.*d*RAD_MM<=mm:resolved[side]+=1
                status=1 if counts[0]+counts[1]==0 else 2
                for side in range(2):
                    if counts[side]>=3:
                        status=max(status,2+admissible(xy[side],counts[side],resolved[side],mm))
                output[i,j]=status
    return output

def assets(m,task,group,tri=None,probes=2048,mask_threshold=.020,force_targets=False):
    if tri is None:tri=geometry(m)
    banks=annotate(m,mask_threshold)
    fac,bank=allocate(m,banks)
    if force_targets or not location(group,task,probes,mask_threshold).exists():
        trig=(banks,*make_distributions(m,banks))
        generate_targets(group,task,m,tri,probes,mask_threshold,trig,force=force_targets)
    panel=load(group,task,m,probes,mask_threshold)
    measures=extent_check(m,banks,fac,bank,task["seed"])
    return tri,panel,measures,banks

def attach(m,panel,measures,mode_list=("macro","raw"),probe_counts=None):
    # A point is present once even when it carries both raw and macro labels.
    prob=int(panel["probes"])
    probe_counts=probe_counts if probe_counts is not None else [prob]
    union=np.zeros(len(panel["z"]),bool);mask={}
    for mode in mode_list:
        for p in probe_counts:
            assert p<=prob
            active=panel[mode]&exposed(panel["first"],p)
            union|=active
            mask[mode,p]=active
    start=int(union.sum())
    common=(panel["P"][union],panel["N"][union],panel["face"][union],panel["z"][union],panel["u"][union])
    if measures is not None:
        d2=measures["P"],measures["N"],measures["face"],np.full(len(measures["P"]),3,"i4"),measures["u"]
        draw=tuple(np.ascontiguousarray(np.concatenate((u,v))) for u,v in zip(common,d2))
    else:draw=common
    active={k:np.r_[v[union],np.zeros(len(draw[0])-start,bool)] for k,v in mask.items()}
    membership=np.r_[panel["bank"][union],np.full(len(draw[0])-start,-1,"i4")]
    # floor via steel H only for scoring. All raw surface draws were independent of camera poses.
    bands=np.clip((draw[0][:,2]*(8./m["steel"])).astype("i4"),0,7)
    labels={};stats=[]
    for (mode,p),on in active.items():
        z=draw[3];raw_n=int(panel["n"])
        an=np.bincount(z[on],minlength=7)
        assert np.all(an)
        bn=np.bincount(bands[on&(z==2)],minlength=8)
        labels[mode,p]=dict(n=an,nb=bn,on=on,body=on&(z==2))
        for j,k in enumerate(ZONES):
            unit_area=panel["mass"][int(mode=="raw"),j]/raw_n
            stats.append(dict(site=m["id"],seed=int(panel["seed"]),probes=p,method=mode,zone=k,raw=raw_n,
                eligible=int(an[j]),exposed_area_m2=an[j]*unit_area,
                represented_area_m2=int(np.sum((panel["z"]==j)&panel[mode]))*unit_area,
                fin_area_m2=np.sum(on&(membership>=0)&(z==j))*unit_area,
                parts=int(np.unique(draw[4][on&(z==j)]).size)))
    return dict(draw=draw,masks=labels,band=bands,split=start,extent=measures,inventory=stats,fin=membership,
        seed=int(panel["seed"]),n=int(panel["n"]),gap=float(panel["gap"]),source_ids=np.flatnonzero(union))

def poses_for(group,m,spec,task):
    if group in ("archive","anchors","twin"):
        src=m["id"] if group=="archive" else ("BlockR" if m["config"]["type"]=="A3" else "5406")
        opts=[r for r in read(ROOT/"reference"/"routes.json") if r["site"]==src]
        if group=="archive" or task["seed"] in [971203,402721,801026]:
            j=[971203,402721,801026].index(task["seed"])
            opts=opts[j::3]
        return [dict(case=q["id"],pose=q["pose"],H=q["H"],h=q["h"],block=src) for q in opts]
    pose0=dict(start=25.,offset=.6,bearing=65.,pitchErr=0.,delta=0.,gap=3.)
    shifts=spec.get("shifts",spec.get("poses",[pose0]))
    tests=[]
    for j,f in enumerate(shifts):
        t={**pose0,**f}
        t["T"]=m["top"]+t["gap"]-t["delta"]
        known=spec.get("prior",dict(H=m["steel"],h=rnd2(m["center"])))
        tests.append(dict(case=m["id"]+"-"+str(j+1),pose=t,H=known["H"],h=known["h"],block=spec.get("group",m["id"])))
    return tests

def setup(tri,base,test,candidates):
    a=test["pose"]
    routes,info=flights(candidates,a["T"],test["H"],test["h"])
    mark=np.array([a["offset"]*math.cos(math.radians(a["bearing"])),a["offset"]*math.sin(math.radians(a["bearing"])),a["T"]+a["delta"]])
    env=tri,base["draw"],mark,a["start"],a["pitchErr"]
    C,idx,H,t=project(env,routes)
    P,N,src,z,u=base["draw"]
    states=states6(P,N,z,C,idx,H,Z_MM)
    return H,t,idx,states,info,C

def scoring(group,m,test,base,ev,out_units=False,save_bands=False,selected=None):
    H,t,indices,states,info,C=ev
    P,N,src,z,u=base["draw"]
    bands=base["band"];offset=base["split"]
    cases=[];units0=[];heights=[]
    for j,(plan,spec) in enumerate(info.items()):
        if selected is not None and plan not in selected:continue
        desc0=spec["info"];x=test["pose"]
        row=dict(group=group,site=m["id"],case=test["case"],block=test.get("block",m["id"]),
             type=m.get("config",{}).get("type",m["id"]),steel=m["steel"],phase=x["start"],T=x["T"],delta=x["delta"],
             plan=plan,mode=spec["mode"],H_obs=spec["request"].get("H",""),h_obs=spec["request"].get("h",""),
             length=desc0["length"],sqrt=desc0["root_pct"],linear=desc0["linear_pct"],
             stress_lo=desc0["stress_lo"],stress_hi=desc0["stress_hi"],
             stops=desc0["stops"],photos=desc0["photos"],ordered=bool(spec["ordered"]),
             budget=base["n"],drawseed=base["seed"],gap_limit=base["gap"])
        s=states[j];D=s>=4;G=s>=3
        if base["extent"] is not None:
            q,units=extent_metrics(base["extent"],s[offset:],out_units)
            row.update(q)
            units0.extend(dict(group=group,site=m["id"],case=row["case"],plan=plan,**q1) for q1 in units)
        graph_cache={}
        for (mode,nprobe),sets in base["masks"].items():
            on=sets["on"];nb=sets["nb"];body=sets["body"]
            sig=on.tobytes()
            if sig not in graph_cache:graph_cache[sig]=graph(H,indices[j],t,on)
            graph0=graph_cache[sig]
            ok=graph0["parts"]==1 and bool(spec["ordered"])
            count=sets["n"]
            g=100*np.bincount(z[on&G],minlength=7)/count
            d=100*np.bincount(z[on&D],minlength=7)/count
            assert np.all(d<=g)
            band_d=np.bincount(bands[body&D],minlength=8)
            band_g=np.bincount(bands[body&G],minlength=8)
            bmin=float((100.*band_d/np.maximum(nb,1)).min())
            gates=(g>=80)&(d>=60)
            short=np.maximum(80-g,0)+np.maximum(60-d,0)
            slack=np.minimum(g-80,d-60)
            complete=bool(ok and gates.all() and band_d.min()>0)
            strict=bool(complete and np.min(nb)>=8 and bmin>=60)
            r=dict(row,method=mode,probes=nprobe,outer=int(on.sum()),connected=graph0["parts"]==1,components=graph0["parts"],
                largest10=graph0["largest10"],min_images=graph0["min_obs"],base=bool(ok and gates[:2].all()),
                shaft_blind=int(np.sum(band_d==0)),shaft_min=bmin,shaft_sparse=int(np.sum(nb<8)),
                G=g.mean(),D=d.mean(),minG=g.min(),minD=d.min(),loss=short.mean()/2.,margin=slack.min(),
                weak=ZONES[int(slack.argmin())],failed="|".join(k for k,b in zip(ZONES,gates) if not b),
                complete=complete,strict=strict,shape_all=bool(strict and row.get("shell_all",False)),incomplete_boxes=row.get("boxes",0)-row.get("complete_boxes",0))
            for q,name in enumerate(ZONES):
                r["G_"+name]=float(g[q]);r["D_"+name]=float(d[q])
            if save_bands:
                for b in range(8):heights.append(dict(group=group,site=m["id"],case=test["case"],plan=plan,method=mode,probes=nprobe,band=b+1,
                               lo=b*m["steel"]/8.,hi=(b+1)*m["steel"]/8.,outer=nb[b],G=band_g[b],D=band_d[b]))
            cases.append(r)
    return cases,units0,heights

def merge_tables(job_dir,target,keys):
    for stem in keys:
        files=sorted(job_dir.glob("*_"+stem+".csv"))
        if not files:continue
        def allrows():
            for f in files:yield from rows(f)
        table(OUT/(target+"_"+stem+".csv"),allrows())

def run(group,candidates=DEFAULT,output=None,n_override=0,probes=2048,secondary=False,raw=True,units=False,save_bands=False,
       start=0,stop=None,force=False):
    if output is None:output=group
    gid="library" if group=="anchors" else group
    if group=="archive":specmap={}
    elif gid=="library":specmap={c["id"]:dict(config=c) for c in read(DATA/"layout_plan.json")}
    else:specmap={v["config"]["id"]:v for v in read(DATA/(group+".json"))}
    jobs=tasks(gid,n_override)
    if group=="anchors":jobs=[dict(name=c,seed=seed,n=n_override or 3072) for c in ("S01","S02","S11","S12") for seed in [971203,402721,801026]]
    d=CACHE/"evaluated"/output;d.mkdir(exist_ok=True,parents=True)
    old=None;tick=time.monotonic();total=0
    probe_counts=[probes] if not secondary else [probes,512]
    modes=["macro","raw"] if raw else ["macro"]
    for i,task in enumerate(jobs):
        if i<start or (stop is not None and i>=stop):continue
        if (ROOT/"pause.flag").exists():raise SystemExit("Checkpoint requested")
        tag=d/("%04d"%i)
        key=json.dumps(dict(task=task,candidates=candidates,modes=modes,probes=probe_counts,units=units,save_bands=save_bands,
                 evaluation=digest(ROOT/"src/evaluate.py"),surfaces=revision(),extent=digest(ROOT/"src/extent.py")),sort_keys=True)
        if not force and tag.with_suffix(".ok").is_file() and tag.with_suffix(".ok").read_text(encoding="utf8")==key:continue
        name=task["name"]
        if old!=name:
            if old is not None:del m,tri
            gc.collect();m=scene(gid,name);tri=geometry(m);old=name
        _,panel,measures,banks=assets(m,task,gid,tri,probes)
        rec=specmap.get(name,{})
        tests=poses_for(group,m,rec,task)
        base=attach(m,panel,measures,modes,probe_counts)
        cases=[];instances=[];heights=[]
        for t in tests:
            ev=setup(tri,base,t,candidates)
            aa,bb,cc=scoring(group,m,t,base,ev,units,save_bands)
            cases.extend(aa);instances.extend(bb);heights.extend(cc)
            del ev
        total+=len(cases)
        for kind,out in [("cases",cases),("units",instances),("bands",heights),("surface",base["inventory"])]:
            if out:table(Path(str(tag)+"_"+kind+".csv"),out)
        tag.with_suffix(".ok").write_text(key,encoding="utf8")
        passed=sum(q["complete"] for q in cases if q["method"]=="macro" and q["probes"]==probes)
        print(output,i+1,len(jobs),name,task["seed"],"n",len(cases),"new area pass",passed,"elapsed",round(time.monotonic()-tick,2),flush=True)
        del base,measures,panel,banks
    merge_tables(d,output,["cases","units","bands","surface"])
    print(output,"done",total,round(time.monotonic()-tick,1),flush=True)

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("groups",nargs="+")
    parser.add_argument("--n",type=int,default=0);parser.add_argument("--probes",type=int,default=2048)
    parser.add_argument("--plans",default=",".join(DEFAULT));parser.add_argument("--name");parser.add_argument("--start",type=int,default=0);parser.add_argument("--stop",type=int)
    for k in ("secondary","macro-only","units","bands","force"):parser.add_argument("--"+k,action="store_true")
    args=parser.parse_args()
    for g in args.groups:run(g,tuple(args.plans.split(",")),args.name,args.n,args.probes,args.secondary,not args.macro_only,args.units,args.bands,args.start,args.stop,args.force)
