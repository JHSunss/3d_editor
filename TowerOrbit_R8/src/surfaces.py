"""Area quadrature on real triangles, independent of object numbers.
Zones retain their own denominators. Primary routes do not participate in defining the evaluation domains."""
from banks import *
from exterior import domain,exposed,pack
import gc

@njit(cache=True)
def jitter(seed,n):
    out=np.empty((n,3))
    state=int(seed)
    for j in range(n):
        for c in range(3):
            state=(state+0x6d2b79f5)&4294967295
            v=((state^(state>>15))*(state|1))&4294967295
            v=(v^((v+(((v^(v>>7))*(v|61))&4294967295))&4294967295))&4294967295
            out[j,c]=((v^(v>>14))&4294967295)/4294967296.
    return out

@njit(cache=True)
def triangle_stats(V,F,indices):
    # Spatial sorting ignores object identity. Resolve coinciding centroids using all three vertex positions.
    mass=np.empty(len(indices));rep=np.empty((len(indices),6))
    for n in range(len(indices)):
        i,j,k=F[indices[n]]
        ax=V[j,0]-V[i,0];ay=V[j,1]-V[i,1];az=V[j,2]-V[i,2]
        bx=V[k,0]-V[i,0];by=V[k,1]-V[i,1];bz=V[k,2]-V[i,2]
        nx=ay*bz-az*by;ny=az*bx-ax*bz;nz=ax*by-ay*bx
        mass[n]=.5*math.sqrt(nx*nx+ny*ny+nz*nz)
        for r in range(3):
            l=V[i,r];h=V[j,r];w=V[k,r]
            rep[n,r]=l+h+w
            rep[n,r+3]=min(l,h,w)
    return mass,rep

def make_distributions(m,banks,keep_raw=True):
    V,F,z,own=(m[n] for n in ("V","F","z","own"))
    factors,bank=allocate(m,banks)
    table={};zone=z[own]
    for j in range(7):
        ix=np.flatnonzero(zone==j).astype("i4")
        a,xyz=triangle_stats(V,F,ix)
        order=np.lexsort((xyz[:,4],xyz[:,3],xyz[:,5],xyz[:,1],xyz[:,0],xyz[:,2]))
        ix=ix[order];a=a[order]
        ok=(a>1.e-14)
        ix=ix[ok];a=a[ok]
        assert len(ix)>0
        adjusted=np.any(factors[ix]!=1.)
        if keep_raw or not adjusted:
            table[j,"raw"]=(ix,np.cumsum(a))
        if adjusted:
            area=a*factors[ix]
            positive=area>1.e-14
            table[j,"macro"]=(ix[positive],np.cumsum(area[positive]))
        else:table[j,"macro"]=table[j,"raw"]
        del xyz,a,order
    return table,bank

def pick(m,table,j,mode,seed,n):
    faces,acc=table[j,mode]
    w=jitter((int(seed)+j*912383)&4294967295,n)
    # One uniform, jittered location in every equal-area stratum.
    ids=faces[np.searchsorted(acc,acc[-1]*(np.arange(n)+w[:,0])/n)]
    tr=m["V"][m["F"][ids]]
    norm=np.cross(tr[:,1]-tr[:,0],tr[:,2]-tr[:,0])
    norm/=np.linalg.norm(norm,axis=1)[:,None]
    a=np.sqrt(w[:,1:2]);b=w[:,2:3]
    P=tr[:,0]*(1.-a)+tr[:,1]*a*(1-b)+tr[:,2]*(a*b)
    z=np.full(n,j,"i4")
    u=m["own"][ids]
    return P,norm,ids,z,u

def draw_all(m,banks,table,bank,n,seed,modes=("macro","raw")):
    # Reuse EXACTLY the same samples outside reweighted zones, avoiding Monte Carlo noise in the ablation.
    separate={int(g["zone"]) for g in banks}
    samples=[];parts=[];mask=[];slots=defaultdict(list);mass={}
    for j in range(7):
        sizes=int(n[j] if isinstance(n,(tuple,list,np.ndarray)) else n)
        for mode in modes:
            if j not in separate and mode!=modes[0]:
                slots[mode].append(slots[modes[0]][-1])
                mass[mode,j]=mass[modes[0],j]
                continue
            d=pick(m,table,j,mode,seed,sizes)
            keep=np.ones(sizes,bool)
            if mode=="macro" and j in separate:
                keep=shadow_mask(d[0],d[1],d[2],d[4],banks,bank)
            samples.append(d)
            mask.append(keep)
            slots[mode].append(len(samples)-1)
            mass[mode,j]=float(table[j,mode][1][-1])
    draw=tuple(np.ascontiguousarray(np.concatenate([d[i] for d in samples])) for i in range(5))
    ids=np.repeat(np.arange(len(samples)),[len(v[0]) for v in samples])
    mask=np.concatenate(mask)
    slots={k:np.isin(ids,v)&mask for k,v in slots.items()}
    return draw,slots,mass

def subset(draw,mask):return tuple(np.ascontiguousarray(d[mask]) for d in draw)
def scene(group,name):
    return source_mesh(name) if group=="archive" else read_mesh(group,name)
def annotate(m,limit=GAP):
    if m["ref"]:m["pieces"]=[]
    return measure_banks(m,limit)
def geometry(m):
    V,F=m["V"],m["F"]
    return V,F,*tree_for(V,F)

def prepare(m,size,seed,probes=2048,limit=GAP,modes=("macro","raw"),tri=None,net=None):
    if net is None:
        groups=annotate(m,limit);t,bank=make_distributions(m,groups,"raw" in modes)
    else:groups,t,bank=net
    draw,slots,mass=draw_all(m,groups,t,bank,size,seed,modes)
    if tri is None:tri=geometry(m)
    first=domain(tri,draw,probes)
    masks={k:a&exposed(first,probes) for k,a in slots.items()}
    return dict(geometry=tri,draw=draw,groups=groups,bank=bank,table=t,slots=slots,mass=mass,
                first=first,masks=masks,seed=seed,probes=probes,n=size)
def stats(m,p):
    draw=p["draw"];z=draw[3];u=draw[4];bank=p["bank"][draw[2]]
    for mode,s in p["slots"].items():
        for j in range(7):
            mask=s&(z==j)
            ok=mask&p["masks"][mode]
            n=int(p["n"][j] if isinstance(p["n"],(tuple,list,np.ndarray)) else p["n"])
            a=p["mass"][mode,j]
            yield dict(site=m["id"],seed=p["seed"],probes=p["probes"],zone=ZONES[j],method=mode,
                    draw=n,candidate=int(mask.sum()),outer=int(ok.sum()),exterior_m2=a*ok.sum()/n,
                    reference_m2=a*mask.sum()/n,fin_exposed_m2=a*(ok&(bank>=0)).sum()/n,
                    fin_count=int((ok&(bank>=0)).sum()),parts_with_samples=len(np.unique(u[ok])))
if __name__=="__main__":
    import sys
    out=[]
    for name in sys.argv[1:]:
        tm=time.monotonic()
        m=scene("library" if name[0]=="S" else "archive",name)
        p=prepare(m,2048,76129,512)
        print(name,round(time.monotonic()-tm,1),"s",len(p["groups"]),len(p["draw"][0]))
        records=list(stats(m,p))
        for a in records:
            if a["zone"] in ["device","support"] and (a["zone"]=="device" or name=="5406"):
                print(a["method"],a["zone"],a["draw"],a["candidate"],a["outer"],round(a["exterior_m2"],2),round(a["fin_exposed_m2"],2),flush=True)
        out+=records
        del p,m
        gc.collect()
    table(REPORT/"surface_preview.csv",out)
