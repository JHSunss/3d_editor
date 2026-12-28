"""Physical fin-bank audit and projected-area quadrature.
Only weights and the target mask change. Never remove a triangle from the occlusion mesh."""
from geos import *
GAP=.020
def measure_banks(m,limit=GAP):
    out=[]
    members=archive_parts(m) if m["ref"] else synthetic_parts(m)
    for i,body,items in members:
        coords=np.stack([v["c"] for v in items])
        sizes=np.stack([v["d"] for v in items])
        nr=len(items);assigned=set()
        for j,p in enumerate(items):
            if j in assigned:continue
            # Select the direction of a repeat from the short cross section, never the long axis.
            best=[]
            for k,width in sorted(enumerate(p["d"]),key=lambda v:v[1]):
                if width>.0082:continue
                direction=pos_dir(p["ax"][k])
                r=(coords-p["c"])@direction
                lateral=np.linalg.norm(coords-p["c"]-np.outer(r,direction),axis=1)
                same=(np.max(abs(sizes-p["d"]),axis=1)<=.0012)&(lateral<.0015)
                ix=[int(l) for l in np.argsort(r) if same[l] and l not in assigned]
                if not ix:continue
                at=ix.index(j);a=b=at
                while a>0 and width-.00035<r[ix[a]]-r[ix[a-1]]<=width+limit+1.e-8:a-=1
                while b+1<len(ix) and width-.00035<r[ix[b+1]]-r[ix[b]]<=width+limit+1.e-8:b+=1
                if b-a+1>len(best):best=ix[a:b+1]
            if len(best)<5:continue
            # Refit the line of centres, then project physical extents. This also handles rotated equipment.
            group=coords[best];direction=pos_dir(np.linalg.svd(group-group.mean(0),full_matrices=False)[2][0])
            ix=sorted(best,key=lambda y:coords[y]@direction)
            r=coords[ix]@direction
            k=abs(p["ax"]@direction).argmax()
            normal_axis=min((u for u in range(3) if u!=k),key=lambda x:p["d"][x])
            e=p["ax"][normal_axis];e=unit(e-direction*(e@direction))
            center=coords[ix].mean(0)
            if e@(center-body)<0:e=-e
            along=unit(np.cross(direction,e));basis=np.array([direction,e,along])
            projection=[]
            for l in ix:
                g=items[l]
                pts=m["V"][m["F"][g["faces"]]].reshape(-1,3)
                d=(pts-g["c"])@basis.T
                projection.append(d.max(0)-d.min(0))
            size=np.array(projection)
            w=size[:,0]
            if np.max(w)>.009 or np.any(w<=0):continue
            gap=np.diff(r)-.5*(w[1:]+w[:-1])
            if np.min(gap)<-.00035 or np.max(gap)>limit+.00012:continue
            gaps=np.maximum(gap,0)
            spans=w+.5*(np.r_[0,gaps]+np.r_[gaps,0])
            assert abs(spans.sum()-(r[-1]-r[0]+.5*(w[-1]+w[0])))<.0015
            low=(coords[ix]@basis.T-.5*size).min(0);high=(coords[ix]@basis.T+.5*size).max(0)
            record=dict(i=i,key=m["ids"][i],zone=m["zones"][i],count=len(ix),basis=basis,lo=low,hi=high,
                 width=w,spans=spans,maxgap=float(gaps.max()),min_gap=float(gaps.min()),
                 depth=float(np.median(size[:,1])),length=float(np.median(size[:,2])),
                 centers=coords[ix],faces=[items[l]["faces"] for l in ix])
            out.append(record)
            assigned.update(ix)
    return out

def allocate(m,banks):
    factors=np.ones(len(m["F"]));bank=np.full(len(factors),-1,dtype="i4")
    for n,g in enumerate(banks):
        e=g["basis"][0]
        for j,f in enumerate(g["faces"]):
            assert np.all(bank[f]<0)
            bank[f]=n
            t=m["V"][m["F"][f]]
            normal=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
            normal/=np.maximum(np.linalg.norm(normal,axis=1)[:,None],1.e-18)
            co=np.minimum(abs(normal@e),1.)
            co[co<1e-7]=0;co[co>1.-1e-9]=1
            # Tangential projected strip represents its own width plus half the two adjacent narrow gaps.
            # End walls remain real lateral surfaces. Internal parallel walls have no separate target area.
            cross_section=np.sqrt(np.maximum(0.,1.-co*co))
            edge=(t.mean(1)-g["centers"][j])@e
            outer=((j==0)&(edge<0))|((j==len(g["faces"])-1)&(edge>0))
            factors[f]=cross_section*(g["spans"][j]/g["width"][j])+co*outer
    return factors,bank

def shadow_mask(P,N,source,objects,banks,bank):
    """A backing point already represented by a pad cannot vote a second time in the same footprint."""
    alive=np.ones(len(P),bool)
    for g in banks:
        ids=np.flatnonzero((objects==g["i"])&(bank[source]==-1))
        if not len(ids):continue
        pos=P[ids]@g["basis"].T
        lo,hi=g["lo"],g["hi"]
        under=(pos[:,0]>=lo[0]-1e-7)&(pos[:,0]<=hi[0]+1e-7)&(pos[:,2]>=lo[2]-1e-7)&(pos[:,2]<=hi[2]+1e-7)
        under&=(pos[:,1]>=lo[1]-.005)&(pos[:,1]<=lo[1]+min(.006,(hi[1]-lo[1])*.45))
        under&=abs(N[ids]@g["basis"][1])>=.75
        alive[ids[under]]=False
    return alive

def bank_rows(m,g):
    return [dict(site=m["id"],item=b["key"],zone=ZONES[b["zone"]],n=b["count"],thick_mm=1000*np.median(b["width"]),
                  maxgap_mm=1000*b["maxgap"],min_gap_mm=1000*b["min_gap"],depth_mm=1000*b["depth"],length_mm=1000*b["length"],
                  span_mm=1000*b["spans"].sum(),along=" ".join("%.6f"%q for q in b["basis"][0])) for b in g]

def audit():
    lines=[]
    for name in ["S01","S11","S12","BlockR","5406"]:
        m=source_mesh(name) if name[0]!="S" else read_mesh("library",name)
        banks=measure_banks(m)
        rows0=bank_rows(m,banks)
        lines.extend(rows0)
        w,k=allocate(m,banks)
        print(name,len(banks),int((k!=-1).sum()),Counter((v["item"].split("-")[0],v["n"]) for v in rows0))
        print("max gap",max([0]+[r["maxgap_mm"] for r in rows0]),"zero target triangles",int((w==0).sum()),flush=True)
        del m,w,k
    table(REPORT/"bank_inventory.csv",lines)
if __name__=="__main__":audit()
