"""Recover equipment sizes from independent noisy pixel matches.
This is a calibrated-camera, known-correspondence synthetic experiment. It is not a 3DGS quality score."""
from evaluate import *
from scipy.spatial import ConvexHull,QhullError

@njit(inline="always")
def mix64(s):
    s=(s+0x6d2b79f5)&4294967295
    v=((s^(s>>15))*(s|1))&4294967295
    v=(v^((v+(((v^(v>>7))*(v|61))&4294967295))&4294967295))&4294967295
    return ((v^(v>>14))&4294967295)/4294967296.

@njit(inline="always")
def measured_bearing(P,c,M,K,k,noise,tag):
    dx=P[0]-c[0];dy=P[1]-c[1];dz=P[2]-c[2]
    z=M[2,0]*dx+M[2,1]*dy+M[2,2]*dz
    a=(M[0,0]*dx+M[0,1]*dy+M[0,2]*dz)/z
    b=(M[1,0]*dx+M[1,1]*dy+M[1,2]*dz)/z
    r=a*a+b*b
    l=1.+r*(k[0]+r*(k[1]+r*k[4]))
    u=a*l+2*k[2]*a*b+k[3]*(r+2*a*a)
    v=b*l+2*k[3]*a*b+k[2]*(r+2*b*b)
    rad=math.sqrt(-2*math.log(max(1.e-12,mix64(tag))))*noise
    angle=2*math.pi*mix64(tag+5849151)
    u+=rad*math.cos(angle)/K[0,0]
    v+=rad*math.sin(angle)/K[1,1]
    x=u;y=v
    for _ in range(12):
        q=x*x+y*y;l=1.+q*(k[0]+q*(k[1]+q*k[4]))
        xx=(u-2*k[2]*x*y-k[3]*(q+2*x*x))/l
        yy=(v-2*k[3]*x*y-k[2]*(q+2*y*y))/l
        x=xx;y=yy
    sc=1/math.sqrt(1+x*x+y*y)
    return ((x*M[0,0]+y*M[1,0]+M[2,0])*sc,(x*M[0,1]+y*M[1,1]+M[2,1])*sc,(x*M[0,2]+y*M[1,2]+M[2,2])*sc)

@njit(parallel=True,cache=True)
def intersect(P,centers,first,second,visible,indices,K,k,noise,seed,frame_tags):
    cloud=np.zeros((len(indices),len(P),3),np.float64)
    count=np.zeros((len(indices),len(P)),np.int32)
    for i in prange(len(P)):
        for r in range(len(indices)):
            xx=xy=xz=yy=yz=zz=xh=yh=zh=0.
            n=0
            for j in indices[r]:
                if j<0:break
                h=visible[i,j]
                if not h:continue
                # Same optical centre counts once, even with two different gimbal pitches.
                M=first[j] if h&1 else second[j]
                frame_tag=frame_tags[j,0 if h&1 else 1]
                x,y,z=measured_bearing(P[i],centers[j],M,K,k,noise,seed+i*17443+frame_tag)
                aa=1.-x*x;ab=-x*y;ac=-x*z;bb=1.-y*y;bc=-y*z;cc=1.-z*z
                xx+=aa;xy+=ab;xz+=ac;yy+=bb;yz+=bc;zz+=cc
                cx,cy,cz=centers[j]
                xh+=aa*cx+ab*cy+ac*cz;yh+=ab*cx+bb*cy+bc*cz;zh+=ac*cx+bc*cy+cc*cz
                n+=1
            if n<2:continue
            a=yy*zz-yz*yz;b=xz*yz-xy*zz;c=xy*yz-xz*yy
            d=xx*zz-xz*xz;e=xz*xy-xx*yz;f=xx*yy-xy*xy
            det=xx*a+xy*b+xz*c
            if det<=1.e-4*n*n*n:continue
            cloud[r,i,0]=(a*xh+b*yh+c*zh)/det
            cloud[r,i,1]=(b*xh+d*yh+e*zh)/det
            cloud[r,i,2]=(c*xh+e*yh+f*zh)/det
            count[r,i]=n
    return cloud,count

def equipment_draw(m,banks,bank,seed,n=640):
    # RAW physical area, independent of the outer-envelope metric. Never select points using a flight.
    samples=[];props=[]
    for p in m["pieces"]:
        i=p["i"];ix=item_faces(m,i)
        ar,rep=triangle_stats(m["V"],m["F"],ix)
        order=np.lexsort((rep[:,4],rep[:,3],rep[:,5],rep[:,1],rep[:,0],rep[:,2]));order=order[ar[order]>1.e-14]
        t={(3,"raw"):(ix[order],ar[order].cumsum())}
        block=pick(m,t,3,"raw",seed+i*73561,n)
        samples.append(block)
        ax=np.array(p["axis"]);center=np.array(p["center"])
        low,high=item_bounds(m,ix,center,ax)
        props.append(dict(ident=m["ids"][i],shape=p["shape"],size=np.sort(high-low),ax=ax,c=center+((low+high)/2)@ax,fin=bool((bank[ix]>=0).any())))
    draw=tuple(np.ascontiguousarray(np.concatenate(block)) for block in zip(*samples))
    return draw,props,bank[draw[2]]>=0

def normalize_rows(p):return p/np.maximum(np.linalg.norm(p,axis=1)[:,None],1.e-12)
def trimmed_range(g,k):
    if k==0:return g.min(0),g.max(0)
    x=np.partition(g,[k,len(g)-1-k],axis=0)
    return x[k],x[-1-k]

def fit_oriented(points):
    # No true centre, axes or dimensions enter this function. Fit from the cloud only.
    if len(points)<20:return None
    y=points.mean(0)
    x=points-y
    cov=x.T@x/len(x)
    w,v=np.linalg.eigh(cov)
    if w[0]<1.e-10:return None
    axes=[v.T]
    try:
        hull=ConvexHull(x)
        tri=x[hull.simplices]
        edge=np.roll(tri,-1,axis=1)-tri
        cross=np.cross(edge[:,0],edge[:,1])
        areas=np.linalg.norm(cross,axis=1)
        use=np.argsort(areas)[-20:]
        normals=normalize_rows(cross[use])
        for j in range(3):
            u=normalize_rows(edge[use,j])
            b=normalize_rows(np.cross(normals,u))
            axes.extend(np.stack([u,b,normals],axis=1))
        # Also pair a normal from a large face with a long edge from another face.
        ed=edge[use].reshape(-1,3)
        long=normalize_rows(ed[np.argsort(np.linalg.norm(ed,axis=1))[-6:]])
        for a in normals[-5:]:
            h=np.tile(a,(len(long),1))
            live=abs(long@a)<.97
            b=normalize_rows(np.cross(h[live],long[live]))
            axes.extend(np.stack((np.cross(b,h[live]),b,h[live]),axis=1))
    except QhullError:return None
    arr=np.asarray(axes)
    coords=(x@arr.reshape(-1,3).T).reshape(len(x),-1,3)
    low,high=trimmed_range(coords,int(.005*len(x)))
    vol=np.prod(high-low,axis=1)
    best=int(vol.argmin())
    dimensions=np.sort(high[best]-low[best])
    origin=y+(.5*(low[best]+high[best]))@arr[best]
    return origin,dimensions

def view_tags(centres,first,second):
    # Identical world centre, orientation and calibration must receive identical perturbations
    # regardless of candidate ordering and whether an additional shot was taken.
    import zlib
    nums=np.zeros((len(centres),2),dtype=np.int64)
    for j,(c,a,b) in enumerate(zip(centres,first,second)):
        for i,r in enumerate((a,b)):
            compact=np.rint(np.r_[c,r.ravel()]*1.e7).astype("<i8")
            nums[j,i]=zlib.crc32(compact.tobytes())
    return nums
def test_clouds(m,tri,case,menu,draw,props,fin,n,level,seed,check=False):
    q=case["pose"]
    center=np.array([q["offset"]*math.cos(math.radians(q["bearing"])),q["offset"]*math.sin(math.radians(q["bearing"])),q["T"]+q["delta"]])
    routes,_=flights(menu,q["T"],case["H"],case["h"])
    t,idx=view_index(list(routes.values()))
    pos,r1,r2,two=place(t,center,q["start"],q["pitchErr"])
    frame_tags=view_tags(pos,r1,r2)
    P,N,face,z,u=draw
    H=visibility(*tri,P,N,face,pos,r1,r2,two,K,DIST,.02,.25)
    diag=None
    if check:
        cl,cnt=intersect(P,pos,r1,r2,H,idx,K,DIST,0.,seed,frame_tags)
        dist=np.linalg.norm(cl-P[None,:,:],axis=2)
        err=dist[cnt>0]
        diag=dict(site=m["id"],points=len(err),p99_um=float(np.quantile(err,.99)*1.e6),max_um=float(err.max()*1.e6))
        assert diag["max_um"]<1.,diag
    cl,cnt=intersect(P,pos,r1,r2,H,idx,K,DIST,level,seed,frame_tags)
    rows=[]
    for j,rule in enumerate(routes):
        for i,o in enumerate(props):
            seg=slice(i*n,(i+1)*n)
            estimates=cl[j,seg];views=cnt[j,seg];tooth=fin[seg]
            for mode in (["all","no_fin_matches"] if o["fin"] else ["all"]):
                valid=(views>0)
                if mode!="all":valid=valid&~tooth
                points=estimates[valid]
                fit=fit_oriented(points)
                rec=dict(site=m["id"],case=case["case"],rule=rule,unit=o["ident"],kind=o["shape"],finned=o["fin"],
                        assumption=mode,noise_px=level,samples=n,n_points=len(points),n_fin=int((valid&tooth).sum()),
                        recovered=fit is not None,pass20=False,pass_known_axis=False)
                for x,truth in zip(("thickness","width","length"),o["size"]):rec[x+"_m"]=truth
                if fit is not None:
                    cc,width=fit
                    low,high=trimmed_range((points-o["c"])@o["ax"].T,int(.005*len(points)))
                    width0=np.sort(high-low)
                    known=1000*abs(width0-o["size"])
                    error=1000*abs(width-o["size"])
                    rec.update(pass20=bool(error.max()<=20.),pass_known_axis=bool(known.max()<=20.),
                               dimension_error_mm=float(error.max()),center_mm=1000*np.linalg.norm(cc-o["c"]),
                               known_axis_error_mm=float(known.max()),point_error_mm=1000*np.median(np.linalg.norm(points-P[seg][valid],axis=1)))
                    for h,k in enumerate(("thickness","width","length")):
                        rec[k+"_fit_m"]=width[h];rec[k+"_abs_mm"]=error[h]
                rows.append(rec)
    return rows,diag

def run_study(group,keys,number=640,noise=.75,max_sites=999,out=None,force=False):
    tic=time.monotonic()
    if out is None:out=group
    dest=CACHE/"measured"/out;dest.mkdir(exist_ok=True,parents=True)
    tasks0=tasks(group);done=[];checks=[]
    lookup={} if group in ("library","archive") else {v["config"]["id"]:v for v in read(DATA/(group+".json"))}
    loaded=None
    for j,task in enumerate(tasks0[:max_sites]):
        if (ROOT/"pause.flag").exists():raise SystemExit("checkpoint")
        stem=dest/("%03d.csv"%j)
        fn=task["name"]
        if stem.exists() and stem.with_suffix(".json").exists() and not force:
            done.extend(rows(stem));checks.append(read(stem.with_suffix(".json")));continue
        if fn!=loaded:
            if loaded is not None:del m,tri
            gc.collect()
            m=scene(group,fn);tri=geometry(m);loaded=fn
        banks=annotate(m);fac,bank=allocate(m,banks)
        seed=task["seed"]+7091357
        d,meta,fin=equipment_draw(m,banks,bank,seed,number)
        shots=poses_for(group,m,lookup.get(m["id"],{}),task)
        batch=[]
        for z,t in enumerate(shots):
            logs,proof=test_clouds(m,tri,t,keys,d,meta,fin,number,noise,seed+z*4096,check=z==0)
            if proof is not None:checks.append(proof)
            batch.extend(logs)
        table(stem,batch);save(stem.with_suffix(".json"),checks[-1]);done.extend(batch)
        print(out,j+1,fn,len(batch),sum(x["pass20"] for x in batch),round(time.monotonic()-tic,2),flush=True)
    save(REPORT/(out+"_triangulation.json"),checks)
    table(OUT/(out+"_measurements.csv"),done)
if __name__=="__main__":
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument("group");cli.add_argument("--out");cli.add_argument("--limit",type=int,default=999)
    cli.add_argument("--noise",type=float,default=.75);cli.add_argument("--n",type=int,default=640)
    cli.add_argument("--names",default="A,U20,K20");cli.add_argument("--force",action="store_true")
    a=cli.parse_args();named=a.names.split(",")
    if "locked" in named:
        named.remove("locked");named.extend(read(RULES/"freeze7.json")["choices"])
    run_study(a.group,named,a.n,a.noise,a.limit,a.out,a.force)
