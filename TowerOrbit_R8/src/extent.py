"""Independent six-sided extent checks for long/short panels and radio-like boxes.
No target depends on candidate camera geometry. Actual triangles, no virtual missing point."""
from surfaces import *
from assembly import item_faces,item_bounds
SIDES=6
WITNESSES=24
CANDIDATES=3072
EPS_M=.020
def boxes(m,banks,fac,ident,seed,n=WITNESSES,eps=EPS_M):
    # The smallest native dimensions considered are 20 mm. Boresight, cross-axis and height vary per box.
    if not len(m["pieces"]):raise ValueError("No box metadata")
    out=[];meta=[]
    for item in m["pieces"]:
        i=item["i"]
        indices=item_faces(m,i)
        center=np.array(item["center"]);ax=np.array(item["axis"])
        s=np.array(item["size"]);ax=ax[np.argsort(s,kind="stable")]
        lo,hi=item_bounds(m,indices,center,ax)
        a,xyz=triangle_stats(m["V"],m["F"],indices)
        order=np.lexsort((xyz[:,4],xyz[:,3],xyz[:,5],xyz[:,1],xyz[:,0],xyz[:,2]))
        w=a[order]*fac[indices[order]];clean=w>1.e-14
        tmp={(3,"macro"):(indices[order][clean],np.cumsum(w[clean]))}
        P,N,f,z,u=pick(m,tmp,3,"macro",seed+120138,CANDIDATES)
        good=shadow_mask(P,N,f,u,[g for g in banks if g["i"]==i],ident)
        loc=(P-center)@ax.T
        # Reject unrelated projections outside the gross enclosure (e.g. connector tips).
        good&=((loc>=lo-.002)&(loc<=hi+.002)).all(1)
        support=[]
        for k in range(3):
            for goal in (lo[k],hi[k]):
                ids=np.flatnonzero(good&(abs(loc[:,k]-goal)<=eps+1.e-9))
                # Use separated, evenly spread points along the surface CDF. No rounding up a thin extremity.
                total=len(ids);support.append(total)
                if not total:continue
                if total>n:ids=ids[((np.arange(n)+.5)*total/n).astype("i4")]
                out.append((len(meta),2*k+int(goal==hi[k]),P[ids],N[ids],f[ids],u[ids]))
        meta.append(dict(index=i,key=m["ids"][i],kind=item["shape"],size=hi-lo,available=support,lo=lo,hi=hi))
    slots=np.full((len(meta),6,n),-1,"i4")
    k=0
    for obj,side,p,_,_,_ in out:
        slots[obj,side,:len(p)]=np.arange(k,k+len(p));k+=len(p)
    target=tuple(np.ascontiguousarray(np.concatenate([q[t] for q in out],axis=0)) for t in [2,3,4,5])
    return dict(items=meta,slots=slots,P=target[0],N=target[1],face=target[2],u=target[3],eps=eps)

@njit(cache=True)
def supported_sides(P,slots,d,sep):
    results=np.zeros((len(slots),6),np.int32)
    spread=np.zeros((len(slots),6),np.uint8)
    for i in range(len(slots)):
        for k in range(6):
            found=False
            for j in range(slots.shape[2]):
                a=slots[i,k,j]
                if a<0 or not d[a]:continue
                results[i,k]+=1
                if found:continue
                for prev in range(j):
                    b=slots[i,k,prev]
                    if b<0 or not d[b]:continue
                    r=(P[a,0]-P[b,0])**2+(P[a,1]-P[b,1])**2+(P[a,2]-P[b,2])**2
                    if r+1.e-15>=sep**2:
                        spread[i,k]=1;found=True;break
    return results,spread

def extent_metrics(obj,states,save=False):
    counts,pass2=supported_sides(obj["P"],obj["slots"],states==4,.02)
    ok=pass2.astype(bool)
    num=len(counts);full=ok.all(1)
    radio=np.array([x["kind"]=="radio" for x in obj["items"]])
    panel=~radio
    q=dict(boxes=num,complete_boxes=int(full.sum()),sides_pct=100.*ok.mean(),
        panels=int(panel.sum()),panels_full=int(full[panel].sum()),radios=int(radio.sum()),radios_full=int(full[radio].sum()),
        any_point_all=bool((counts>0).all()),shell_all=bool(full.all()),shell_frac=100.*full.mean(),
        missing_witness=int(((obj["slots"]>=0).sum(2)<2).sum()),
        strong_shell_pct=100.*(counts>=3).all(1).mean(),worst_sides=int(ok.sum(1).min()),
        small_pct=100.*ok[:,:2].mean(),mid_pct=100.*ok[:,2:4].mean(),long_pct=100.*ok[:,4:].mean())
    records=[]
    if save:
        for i,g in enumerate(obj["items"]):
            rec=dict(unit=g["key"],kind=g["kind"],complete=bool(full[i]),sides=int(ok[i].sum()))
            for j,k in enumerate(("minor","middle","major")):
                rec[k+"_m"]=g["size"][j]
                for d,s in enumerate(["_lo","_hi"]):
                    rec[k+s]=int(counts[i,2*j+d]);rec[k+s+"_pass"]=int(ok[i,2*j+d])
            records.append(rec)
    return q,records
