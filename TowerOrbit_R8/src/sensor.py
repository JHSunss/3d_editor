"""Exact ray-first geometry sensor. No textures, lights, GPS or imagery are assumed.
Example: python -B src/sensor.py models/HI-A3-01 --frames 33,34,77,91 --width 5280
"""
from core import *
from PIL import Image
import argparse
PALETTE=np.array([[12,34,47],[135,157,163],[239,173,90],[172,186,198],[84,215,194],[117,168,250],[242,119,119],[209,165,255]],dtype="u1")

@njit(cache=True)
def nearest(V,F,h,order,b,C,dx,dy,dz):
    x,y,z=C
    rx=1./dx if abs(dx)>1.e-14 else 1.e15
    ry=1./dy if abs(dy)>1.e-14 else 1.e15
    rz=1./dz if abs(dz)>1.e-14 else 1.e15
    i=0;best=1.e10;idx=-1
    while i<len(h):
        x0,x1=(b[i,0]-x)*rx,(b[i,3]-x)*rx
        y0,y1=(b[i,1]-y)*ry,(b[i,4]-y)*ry
        z0,z1=(b[i,2]-z)*rz,(b[i,5]-z)*rz
        if max(min(x0,x1),min(y0,y1),min(z0,z1),.1)>min(max(x0,x1),max(y0,y1),max(z0,z1),best):
            i=h[i,2];continue
        if h[i,0]>=0:
            for j in range(h[i,0],h[i,1]):
                f=order[j]
                a,b0,c=F[f]
                ax,ay,az=V[a]
                ex,ey,ez=V[b0,0]-ax,V[b0,1]-ay,V[b0,2]-az
                wx,wy,wz=V[c,0]-ax,V[c,1]-ay,V[c,2]-az
                hx,hy,hz=dy*wz-dz*wy,dz*wx-dx*wz,dx*wy-dy*wx
                det=ex*hx+ey*hy+ez*hz
                if abs(det)<1.e-14:continue
                tx,ty,tz=x-ax,y-ay,z-az
                u=(tx*hx+ty*hy+tz*hz)/det
                if u<0 or u>1:continue
                qx,qy,qz=ty*ez-tz*ey,tz*ex-tx*ez,tx*ey-ty*ex
                w=(dx*qx+dy*qy+dz*qz)/det
                if w<0 or w+u>1:continue
                t=(wx*qx+wy*qy+wz*qz)/det
                if t>=.1 and t<best:best=t;idx=f
        i+=1
    return idx,best

@njit(parallel=True,cache=True)
def render(V,F,h,order,b,owners,C,R,K,dist,w,height):
    out=np.zeros((height,w),np.uint16)
    z=np.zeros((height,w),np.float32)
    for j in prange(height):
        for i in range(w):
            x0=((i+.5)*5280./w-K[0,2])/K[0,0]
            y0=((j+.5)*3956./height-K[1,2])/K[1,1]
            x,y=x0,y0
            for _ in range(10):
                r=x*x+y*y
                k=1.+r*(dist[0]+r*(dist[1]+r*dist[4]))
                q=(x0-2*dist[2]*x*y-dist[3]*(r+2*x*x))/k
                y=(y0-dist[2]*(r+2*y*y)-2*dist[3]*x*y)/k
                x=q
            dx=x*R[0,0]+y*R[1,0]+R[2,0]
            dy=x*R[0,1]+y*R[1,1]+R[2,1]
            dz=x*R[0,2]+y*R[1,2]+R[2,2]
            face,depth=nearest(V,F,h,order,b,C,dx,dy,dz)
            if face>=0:
                out[j,i]=1+owners[face]
                z[j,i]=depth
    return out,z

def source(folder):
    if (folder/"mesh.bin").exists():
        n=read(folder/"mesh.json")
        with (folder/"mesh.bin").open("rb") as f:
            v=np.fromfile(f,"<f8",n[0]).reshape(-1,3)
            faces=np.fromfile(f,"<u4",n[1]).astype("i4").reshape(-1,3)
            own=np.fromfile(f,"<u4",n[2]).astype("i4")
    else:
        from sys import path
        path.insert(0,str(ROOT/"tools"))
        from formats import readglb
        part=read(folder/"parts.json")
        seen={x["instance"]:x["id"]-1 for x in part}
        vv=[];ff=[];parts=[];offset=0
        for name,p,f in readglb(folder/(folder.name+".glb")):
            vv.append(p);ff.append(f+offset);parts.extend([seen[name]]*len(f));offset+=len(p)
        v=np.vstack(vv)
        faces=np.vstack(ff)
        own=np.array(parts,"i4")
    assert own.max()<65534
    return v,faces,own

def run(folder,frames,width,outdir):
    info=read(folder/"cameras.json")
    labels=read(folder/"parts.json")
    palette=np.array([0]+[u["zone"] for u in labels],"u1")
    assert np.allclose(K,info["intrinsics"]["K"]) and np.allclose(DIST,info["intrinsics"]["brown_k1k2p1p2k3"])
    v,f,u=source(folder)
    h=round(width*3956/5280);tree=tree_for(v,f)
    chosen=range(1,len(info["poses"])+1) if frames=="all" else [int(k) for k in frames.split(",")]
    assert all(1<=k<=len(info["poses"]) for k in chosen)
    outdir.mkdir(exist_ok=True,parents=True)
    rows0=[]
    for i in chosen:
        if (ROOT/"pause.flag").exists():raise SystemExit("paused")
        r=info["poses"][i-1];start=time.perf_counter()
        ids,z=render(v,f,*tree,u,np.asarray(r["center"],float),np.asarray(r["R"],float),K,DIST,width,h)
        mask=palette[ids]
        fn=r["id"]
        Image.fromarray(ids).save(outdir/(fn+"_id.png"))
        Image.fromarray(mask).save(outdir/(fn+"_zone.png"))
        Image.fromarray(PALETTE[mask]).save(outdir/(fn+"_preview.png"))
        np.savez_compressed(outdir/(fn+"_depth.npz"),z_m=z)
        assert (ids>0).any() and np.all((ids>0)==(z>0))
        rows0.append(dict(**r,visible_instances=int(len(np.unique(ids[ids>0]))),foreground_pixels=int((ids>0).sum()),
                 zone_pixels=np.bincount(mask.ravel(),minlength=8).tolist()))
        print(info["site"],fn,width,h,rows0[-1]["visible_instances"],round(time.perf_counter()-start,1),flush=True)
    save(outdir/"index.json",dict(source=info["site"],width=width,height=h,projection="original K scaled by (width/5280,height/3956); pixel centres at x+0.5,y+0.5",
            intrinsics=info["intrinsics"],depth="positive camera Z in metres (not range); 0 = background",instance="uint16, 1-based, see parts.json",
            zone=["background"]+list(ZONES),frames=rows0))
    save(outdir/"parts.json",labels)
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("model",type=Path,default=ROOT/"models/S12",nargs="?")
    parser.add_argument("--width",type=int,default=1320)
    parser.add_argument("--frames",default="1,21,41,42,81")
    parser.add_argument("--out",type=Path,help="Destination. Default is a separate local preview directory.")
    args=parser.parse_args()
    if not 160<=args.width<=5280:raise SystemExit("width must be in [160,5280]")
    target=args.out or (ROOT/"cache"/"render"/(args.model.resolve().name+"_"+str(args.width)))
    run(args.model.resolve(),args.frames,args.width,target.resolve())
    print("Output",target.resolve())
