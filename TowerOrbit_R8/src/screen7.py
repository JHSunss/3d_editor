"""Exact geometric screen on development layouts. Cache distinct ray positions and overlaps, never site-specific polices."""
from study7 import *
import pandas as pd
from scipy.stats import qmc
from collections import defaultdict

def flash_set(steps,indices):
    has=steps[:,3]!=steps[:,4]
    width=indices.shape[1]+max(sum(has[t[t>=0]]) for t in indices)
    out=np.full((len(indices),width),-1,"i4")
    for j,row in enumerate(indices):
        v=row[row>=0]
        out[j,:len(v)]=2*v
        two=v[has[v]]
        out[j,len(v):len(v)+len(two)]=2*two+1
    return out

@njit(inline="always")
def weight64(v):
    v-=((v>>np.uint64(1))&np.uint64(0x5555555555555555))
    v=(v&np.uint64(0x3333333333333333))+((v>>np.uint64(2))&np.uint64(0x3333333333333333))
    return np.int32((((v+(v>>np.uint64(4)))&np.uint64(0x0F0F0F0F0F0F0F0F))*np.uint64(0x0101010101010101))>>np.uint64(56))

@njit(cache=True)
def connectivity(H,I):
    # All rows of H here are common exterior targets, never the independent six-side samples.
    n,m=H.shape
    ncols=(n+63)//64
    W=np.zeros((2*m,ncols),np.uint64)
    size=np.zeros(2*m,np.int32)
    for i in range(n):
        j=i//64;bit=np.uint64(1)<<np.uint64(i%64)
        for k in range(m):
            code=H[i,k]
            if code&1:
                size[2*k]+=1;W[2*k,j]|=bit
            if code&2:
                size[2*k+1]+=1;W[2*k+1,j]|=bit
    lookup=np.zeros((2*m,2*m),np.int8)
    complete=np.zeros(len(I),np.uint8)
    adj=np.empty(I.shape[1],np.int32)
    for h in range(len(I)):
        seq=I[h];n0=0;bad=False
        for j in range(len(seq)):
            if seq[j]<0:break
            if size[seq[j]]<8:
                bad=True;break
            adj[n0]=seq[j];n0+=1
        if bad or n0<2:continue
        queue=0;found=1
        while queue<found and found<n0:
            x=adj[queue];queue+=1;pos=found
            while pos<n0:
                y=adj[pos]
                if x//2!=y//2:
                    if lookup[x,y]==0:
                        threshold=max(8,(min(size[x],size[y])+49)//50)
                        together=0
                        for z in range(ncols):
                            together+=weight64(W[x,z]&W[y,z])
                            if together>=threshold:break
                        lookup[x,y]=1 if together>=threshold else -1
                        lookup[y,x]=lookup[x,y]
                    if lookup[x,y]==1:
                        adj[pos]=adj[found];adj[found]=y;found+=1
                pos+=1
        complete[h]=int(found==n0)
    return complete

@njit(cache=True)
def count_regions(states0,z,bands):
    counts=np.zeros((len(states0),7,2),np.int32)
    shaft=np.zeros((len(states0),8),np.int32)
    for r in range(len(states0)):
        for j in range(len(z)):
            k=z[j];s=states0[r,j]
            if s>=3:counts[r,k,0]+=1
            if s>=4:
                counts[r,k,1]+=1
                if k==2:shaft[r,bands[j]]+=1
    return counts,shaft

def quick(m,data,test,base,ev,check=False):
    H,t,ix,st,spec,C=ev
    meta=next(iter(base["masks"].values()))
    assert len(base["masks"])==1 and base["split"]==len(H) and meta["on"].all() and base["extent"] is None
    status=connectivity(H,flash_set(t,ix))
    cnt,bn=count_regions(st,base["draw"][3],base["band"])
    g=100.*cnt[:,:,0]/meta["n"][None,:];d=100.*cnt[:,:,1]/meta["n"][None,:]
    band=(100.*bn/np.maximum(meta["nb"],1)[None,:]).min(1)
    margin=np.minimum(g-80.,d-60.)
    weakest=margin.argmin(1)
    areas=margin.min(1);height_ok=bool(meta["nb"].min()>=8)
    log=[]
    for j,(key,f) in enumerate(spec.items()):
        ok=bool(status[j] and f["ordered"])
        full=bool(ok and areas[j]>=0 and band[j]>0)
        strict=bool(full and height_ok and band[j]>=60.)
        r=f["info"];obs=test["pose"]
        a=dict(site=m["id"],family=m["config"]["type"],case=test["case"],T=obs["T"],delta=obs["delta"],rule=key,mode=f["mode"],
                 stops=r["stops"],photos=r["photos"],distance=r["length"],q05=r["root_pct"],q10=r["linear_pct"],
                 graph=int(status[j]),order=int(f["ordered"]),area=int(full),ok=int(strict),
                 margin=areas[j],band=band[j],weak=ZONES[weakest[j]],G=g[j].mean(),D=d[j].mean(),
                 G_cabinet=g[j,1],G_shaft=g[j,2],G_device=g[j,3],G_support=g[j,4],D_cable=d[j,5],G_cable=g[j,5])
        log.append(a)
    if check:
        original_score,_,_=scoring("learn7",m,test,base,ev,False,False)
        for x,y in zip(log,original_score):
            assert x["rule"]==y["plan"] and x["graph"]==y["connected"] and x["area"]==y["complete"] and x["ok"]==y["strict"],(x,y)
            assert abs(x["G"]-y["G"])+abs(x["D"]-y["D"])+abs(x["margin"]-y["margin"])<1e-8
        print("Independent graph and score cross-check",len(log),flush=True)
    return log

def train_rank(d):
    df=d.reset_index(drop=True).copy()
    baseline=df[df.rule=="MixU"].set_index("case")
    df["baseline"]=df.case.map(baseline.ok)
    df["lost"]=((df.ok==0)&(df.baseline==1))
    df["given"]=(df.ok==1)&(df.baseline==1)
    df["worst"]=np.minimum(20,np.maximum(0,4-df.margin))+.20*np.minimum(25,np.maximum(0,65.-df.band))
    df["expensive"]=np.maximum(df.q05,df.q10)
    s=df.groupby(["rule","mode","site"],sort=False).agg(case_rate=("ok","mean"),site_all=("ok","min"),area=("area","mean"),
            weak=("worst","max"),given=("given","sum"),lost=("lost","sum"),q1=("q10","mean"),q05=("q05","mean"),
            top=("expensive","max"),g=("G","mean"),d=("D","mean"),minstop=("stops","min"),maxstop=("stops","max"),
            minphoto=("photos","min"),maxphoto=("photos","max")).reset_index()
    z=s.groupby(["rule","mode"],sort=False).agg(rate=("case_rate","mean"),all_rate=("site_all","mean"),whole=("site_all","sum"),
           area=("area","mean"),risk=("weak","mean"),kept=("given","sum"),lost=("lost","sum"),q10=("q1","mean"),
           q05=("q05","mean"),largest=("top","max"),G=("g","mean"),D=("d","mean"),minstop=("minstop","min"),
           maxstop=("maxstop","max"),minphoto=("minphoto","min"),maxphoto=("maxphoto","max")).reset_index()
    z["cost"]=np.maximum(z.q10,z.q05);z["coverage"]=100*(.5*z.rate+.25*z.all_rate+.15*z.area+.1*z.kept/(z.kept+z.lost).clip(lower=1))
    z["priority"]=z.coverage-.4*z.risk-.08*z.cost
    return z.sort_values(["priority","cost","rule"],ascending=[False,True,True])

def train7(label,menu,group="learn7",low=0,high=None,force=False):
    assert group=="learn7","Training restricted to development only"
    menu=named_rules(menu)
    assert len(menu)==len(set(q["id"] for q in menu))
    assert "MixU" in {q["id"] for q in menu}
    inputs=entries(group);batch=tasks(group)
    path=CACHE/"screen"/label;path.mkdir(parents=True,exist_ok=True)
    stamp=hashlib.sha256(json.dumps(menu,sort_keys=True).encode()).hexdigest()
    tx=path/"rules.json"
    if tx.exists():assert read(tx)["hash"]==stamp
    save(tx,dict(hash=stamp,menu=menu))
    tick=time.monotonic();n=0
    for j,task in enumerate(batch):
        if j<low or high is not None and j>=high:continue
        if (ROOT/"pause.flag").exists():raise SystemExit("Paused at model boundary")
        p=path/(task["name"]+".csv")
        if p.is_file() and not force:continue
        m=scene(group,task["name"]);tri=geometry(m)
        spec=inputs[m["id"]]
        base=panels(group,task,m,tri,2048,with_shape=False)
        block=[]
        for i,test in enumerate(poses_for(group,m,spec,task)):
            ev=prepare7(tri,base,test,menu)
            if j==0 and i==0:print("distinct visibility columns",len(ev[1]),"points",len(ev[0]),flush=True)
            block+=quick(m,spec,test,base,ev,j==0 and i==0)
            del ev
        tmp=p.with_suffix(".writing");table(tmp,block);tmp.replace(p)
        n+=1
        print(label,j+1,"/",len(batch),task["name"],"rules",len(menu),round(time.monotonic()-tick,1),flush=True)
        del m,tri,base
        if n%4==0:gc.collect()
    available=sorted(path.glob("*.csv"))
    if len(available)==len(batch):
        df=pd.concat([pd.read_csv(x,encoding="utf-8-sig") for x in available],ignore_index=True)
        assert not df.duplicated(["rule","case"]).any()
        assert len(df)==sum(len(x["poses"]) for x in inputs.values())*len(menu)
        z=train_rank(df)
        z.to_csv(OUT/(label+"_rank.csv"),index=False,encoding="utf-8-sig")
        df.to_csv(OUT/(label+"_screen.csv"),index=False,encoding="utf-8-sig")
        for cap in (85,92.18):
            print("Nominal mean <=",cap,flush=True)
            print(z[z.cost<=cap].groupby("mode").head(3).round(3).to_string(index=False),flush=True)
        return z

if __name__=="__main__":
    label=sys.argv[1]
    src=read(RULES/(label+".json"))
    train7(label,src["menu"] if isinstance(src,dict) else src)
