"""Absolute geometric and detail support. No flight is ever passed as a reference."""
from engine import *
Z_MM=np.array([60.,40.,40.,20.,20.,15.,20.])
F_EFF=float(K[0,0])
G_MIN,D_MIN=80.,60.

LOW10=math.cos(math.radians(10.))
HIGH60=math.cos(math.radians(60.))
LO12=math.cos(math.radians(12.))
HI55=math.cos(math.radians(55.))
RAD_MM=1000./F_EFF
INF=1.e9

def project(env, named, marginal=.02, cosmin=.25):
    """One output column per stop; two pitches at one stop are OR'ed only in scoring."""
    tri,draw,mark,start,pitcherr=env
    targets,idx=view_index(list(named.values()))
    c,r1,r2,two=place(targets,mark,start,pitcherr)
    hits=visibility(*tri,*draw[:3],c,r1,r2,two,K,DIST,marginal,cosmin)
    return c,idx,hits,targets

@njit(inline="always")
def polar(p,n,c):
    x,y,z=c[0]-p[0],c[1]-p[1],c[2]-p[2]
    d=math.sqrt(x*x+y*y+z*z)
    inv=1./d
    x,y,z=x*inv,y*inv,z*inv
    co=x*n[0]+y*n[1]+z*n[2]
    return x,y,z,d,co

@njit(cache=True)
def admissible(xy,n,k,mm):
    # Used in the broad screen. Operates on one side of the local surface.
    if n<3:
        return 0
    ok=False
    for a in range(n-1):
        x,y,z,d=xy[a,0],xy[a,1],xy[a,2],xy[a,3]
        if ok and (k<3 or 2.*d*RAD_MM>mm):
            continue
        for b in range(a+1,n):
            e=xy[b,3]
            dot=x*xy[b,0]+y*xy[b,1]+z*xy[b,2]
            if dot < HIGH60-1.e-12 or dot > LOW10+1.e-12:
                continue
            ok=True
            if k<3:
                return 1
            if 2.*max(d,e)*RAD_MM > mm:
                continue
            if (.75*RAD_MM)**2*(d*d+e*e)<=mm*mm*(1.-dot*dot):
                return 2
    return int(ok)

@njit(parallel=True,cache=True)
def fast_count(P,N,z,good,cam,indices,H,width):
    out=np.zeros((len(indices),7,2),np.int32)
    for r in prange(len(indices)):
        nmax=indices.shape[1]
        xy=np.empty((2,nmax,4),np.float64)
        counts=np.empty(2,np.int32)
        detail=np.empty(2,np.int32)
        ix=indices[r]
        for j in range(len(P)):
            if not good[j]:
                continue
            w=width[z[j]]
            counts[0]=counts[1]=detail[0]=detail[1]=0
            for k in ix:
                if k<0:
                    break
                if H[j,k]==0:
                    continue
                x,y,t,d,co=polar(P[j],N[j],cam[k])
                side=int(co<0.)
                q=counts[side]
                xy[side,q,0]=x
                xy[side,q,1]=y
                xy[side,q,2]=t
                xy[side,q,3]=d
                counts[side]+=1
                if 2.*d*RAD_MM<=w:
                    detail[side]+=1
            best=0
            for side in range(2):
                if counts[side]>=3:
                    best=max(best,admissible(xy[side],counts[side],detail[side],w))
                    if best==2:
                        break
            if best>0:
                out[r,z[j],0]+=1
                if best==2:
                    out[r,z[j],1]+=1
    return out

@njit(cache=True)
def limit(a,n,mode,rank):
    # a columns: unit vector xyz, range in m, abs incidence cosine
    k=5 if mode==1 else 3
    if n<k:
        return INF
    px=3. if mode==1 else 2.
    sigma=1. if mode==1 else .75
    cmin=HI55 if mode==1 else HIGH60
    cmax=LO12 if mode==1 else LOW10
    for j in range(k):
        rank[j]=INF
    for j in range(n):
        val=INF if mode==1 and a[j,4]<.35 else px*RAD_MM*a[j,3]
        if mode==2:
            val/=a[j,4]
        a[j,5]=val
        pos=k-1
        if val<rank[pos]:
            while pos>0 and val<rank[pos-1]:
                rank[pos]=rank[pos-1]
                pos-=1
            rank[pos]=val
    base=rank[k-1]
    if base>=INF:
        return INF
    best=INF
    for j in range(n-1):
        lj=a[j,5]
        if lj>=best:
            continue
        x,y,z,d=a[j,0],a[j,1],a[j,2],a[j,3]
        for b in range(j+1,n):
            lk=a[b,5]
            if lk>=best:
                continue
            t=x*a[b,0]+y*a[b,1]+z*a[b,2]
            if t<cmin-1.e-12 or t>cmax+1.e-12:
                continue
            e=a[b,3]
            err=sigma*RAD_MM*math.sqrt((d*d+e*e)/(1.-t*t))
            best=min(best,max(lj,lk,err))
            if best<=base:
                return base
    return max(base,best)

@njit(parallel=True,cache=True)
def profiles(P,N,cam,indices,H):
    # [route, point, attributes]: number same-side visible centres (max across sides),
    # smallest widths for G3/D3, S5 and incidence-corrected F3 in mm.
    out=np.empty((len(indices),len(P),4),np.float64)
    for r in prange(len(indices)):
        a=np.empty((2,indices.shape[1],6),np.float64)
        rank=np.empty(5,np.float64)
        cc=np.empty(2,np.int32)
        for j in range(len(P)):
            cc[0]=cc[1]=0
            for k in indices[r]:
                if k<0:
                    break
                if H[j,k]==0:
                    continue
                x,y,z,d,co=polar(P[j],N[j],cam[k])
                s=int(co<0.)
                q=cc[s]
                a[s,q,0],a[s,q,1],a[s,q,2]=x,y,z
                a[s,q,3],a[s,q,4]=d,abs(co)
                cc[s]+=1
            out[r,j,0]=max(cc[0],cc[1])
            for mode in range(3):
                best=INF
                for s in range(2):
                    if cc[s]>=3:
                        best=min(best,limit(a[s],cc[s],mode,rank))
                out[r,j,1+mode]=best
    return out

def graph(raw,idx,targets,mask):
    from scipy.sparse.csgraph import connected_components
    # Test a potential overlap graph of all actual shutter events, not chronological links.
    # Columns are exposures. Same-position images cannot create a stereo baseline.
    idx=idx[idx>=0]
    main=raw[:,idx]
    twice=np.flatnonzero(targets[idx,3]!=targets[idx,4])
    cols=np.column_stack([main&1,(main[:,twice]>>1)&1])
    centres=np.r_[idx,idx[twice]]
    a=np.ascontiguousarray(cols[mask].T,dtype=np.float32)
    pair=a@a.T
    count=np.diag(pair)
    mn=np.minimum(count[:,None],count[None,:])
    cross=centres[:,None]!=centres[None,:]
    active=cross & (pair>=8) & (pair>=.02*mn)
    parts,labels=connected_components(active,directed=False)
    isolated=(~active.any(1)).sum()
    p99=np.bincount(labels).max()
    levels=[]
    for tau in [.05,.10]:
        adj=cross & (pair>=12) & (pair>=tau*mn)
        _,lab=connected_components(adj,directed=False)
        levels.append(100.*np.bincount(lab).max()/len(labels))
    return dict(images=len(centres),min_obs=int(count.min()),empty_views=int((count==0).sum()),
                isolated=int(isolated),parts=int(parts),largest=100.*p99/len(labels),
                largest05=levels[0],largest10=levels[1])

