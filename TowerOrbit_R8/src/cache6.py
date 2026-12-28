"""Build reusable independent surface panels. Snapshots contain no planned cameras or scores."""
from surfaces import *
import sys

DB=CACHE/"targets"
def revision():
    return digest(ROOT/"src/surfaces.py")+digest(ROOT/"src/banks.py")+digest(ROOT/"src/geos.py")
def tasks(group,override=0):
    if group=="archive":
        return [dict(name=k,seed=s,n=override or 3072) for k in ["BlockR","5406"] for s in (971203,402721,801026)]
    if group=="library":
        return [dict(name=x["id"],seed=x["seed"]+928341,n=override or 2048) for x in read(DATA/"layout_plan.json")]
    entries=read(DATA/(group+".json"))
    return [dict(name=x["config"]["id"],seed=x.get("areaSeed",x.get("drawSeed",x.get("seed",x["config"]["seed"]))+58391711),
            n=override or x.get("areaN",2048)) for x in entries]
def location(group,task,nprobes=2048,limit=.020):
    directory=DB/group
    directory.mkdir(exist_ok=True,parents=True)
    return directory/("%s_%s_%s_%d_%d.npz"%(task["name"],task["seed"],task["n"],nprobes,round(limit*100000)))
def signature(m):
    if "signature" in m:return revision()+m["signature"]
    return revision()+hashlib.sha256(np.ascontiguousarray(m["V"]).data).hexdigest()+hashlib.sha256(np.ascontiguousarray(m["F"]).data).hexdigest()
def generate(group,task,m,tri,probes=2048,limit=.020,net=None,force=False):
    dest=location(group,task,probes,limit);sig=signature(m)
    if dest.exists() and not force:
        with np.load(dest,allow_pickle=False) as a:
            if a["signature"].item()==sig:return False
    p=prepare(m,task["n"],task["seed"],probes,limit,tri=tri,net=net)
    P,N,src,z,u=p["draw"]
    mass=np.array([[p["mass"][k,j] for j in range(7)] for k in ("macro","raw")])
    attrs=dict(P=P,N=N,face=src,z=z,u=u,macro=p["slots"]["macro"],raw=p["slots"]["raw"],mass=mass,
               first=p["first"],bank=p["bank"][src],signature=sig,seed=task["seed"],probes=probes,n=task["n"],gap=limit)
    tmp=dest.with_suffix(".staging.npz")
    np.savez(tmp,**attrs);tmp.replace(dest)
    return True

def load(group,task,m,nprobes=2048,limit=.020):
    dest=location(group,task,nprobes,limit)
    with np.load(dest,allow_pickle=False) as f:
        a={k:f[k] for k in f.files}
    assert a["signature"].item()==signature(m),"Stale target panel "+str(dest)
    assert np.array_equal(a["u"],m["own"][a["face"]])
    return a

def prepare_group(group,n_override=0,probes=2048,force=False):
    tick=time.monotonic();previous=None;num=0
    jobs=tasks(group,n_override)
    for j,task in enumerate(jobs):
        if (ROOT/"pause.flag").exists():raise SystemExit("Checkpoint requested")
        if previous!=task["name"]:
            if previous is not None:del tri,net,m
            previous=task["name"];gc.collect()
            m=scene(group,previous);tri=geometry(m)
            banks=annotate(m);net=(banks,*make_distributions(m,banks))
        result=generate(group,task,m,tri,probes,net=net,force=force)
        num+=int(result)
        if j<2 or (j+1)%3==0 or j+1==len(jobs):
            print(group,j+1,"/",len(jobs),task["name"],"built",num,round(time.monotonic()-tick,1),flush=True)
    del m,tri,net;gc.collect()
if __name__=="__main__":
    import argparse
    b=argparse.ArgumentParser()
    b.add_argument("groups",nargs="+");b.add_argument("--n",type=int,default=0)
    b.add_argument("--probes",type=int,default=2048);b.add_argument("--force",action="store_true")
    args=b.parse_args()
    for group in args.groups:prepare_group(group,args.n,args.probes,args.force)
