"""R3. Blind image processing. No model, pose, ground-truth, or site input."""
import math
import numpy as np
import cv2 as cv
from numba import njit

BINS=18
CELL=2
# Screen coordinate convention x=right,y=down; orientations modulo pi.
def segments(image,gray_only=False):
    gray=cv.cvtColor(image,cv.COLOR_BGR2GRAY)
    planes=[gray]
    if not gray_only:
        planes.append(cv.transform(image,np.array([[-1.,-1.,2.,128.]],np.float32)))
    lsd=cv.createLineSegmentDetector(cv.LSD_REFINE_NONE,.78,.64,1.4)
    result=[]
    for j,v in enumerate(planes):
        line=lsd.detect(v)[0]
        if line is None:continue
        a=line[:,0,:2];b=line[:,0,2:];d=b-a
        lengths=np.maximum(.1,np.sqrt(np.sum(d*d,axis=1)))
        part=np.column_stack([.5*(a+b),d/lengths[:,None],lengths,np.full(len(a),j,dtype='f')])
        result.append(part[lengths>=7.5])
    if not len(result):return np.empty((0,6),'f')
    return np.ascontiguousarray(np.vstack(result),np.float32)

@njit(cache=True,nogil=True)
def create_field(lines,w,h):
    """Sparse soft support for parallel line segments, collapsed to 2-pixel cells."""
    mw=(w+1)//CELL;mh=(h+1)//CELL
    votes=np.zeros((BINS,mh,mw),dtype=np.uint8)
    for i in range(len(lines)):
        x,y,dx,dy,size,ch=lines[i]
        a=math.atan2(dy,dx)*(BINS/math.pi)
        k=int(math.floor(a+.5))
        v=min(1.,.27+.023*size)
        n=int(size/CELL+.5)
        for j in range(-1,2):
            b=(k+j)%BINS
            strength=255*v*max(0.,1.-.35*(a-k-j)**2)
            if strength<30:continue
            for u in range(-1,n+2):
                shift=u-.5*n
                fx=x/CELL+shift*dx
                fy=y/CELL+shift*dy
                px=int(fx+.5);py=int(fy+.5)
                if min(px,py)<3 or px>=mw-3 or py>=mh-3:continue
                for off in range(-2,3):
                    r=int(px-dy*off+.5);s=int(py+dx*off+.5)
                    t=int(strength*(1.-.13*abs(off)-.065*off*off))
                    if t>votes[b,s,r]:votes[b,s,r]=t
    return votes

@njit(cache=True,inline='always')
def vs(v,b,x,y):
    i=int(x+.5);j=int(y+.5)
    if 0<=j<v.shape[1] and 0<=i<v.shape[2]:return int(v[b,j,i])
    return 0

@njit(cache=True,inline='always')
def align(v,b,x,y,dx,dy,wid):
    return max(vs(v,b,x,y),.85*vs(v,b,x-dy*wid,y+dx*wid),.85*vs(v,b,x+dy*wid,y-dx*wid))

@njit(cache=True,nogil=True)
def seeds(lines,v,w,h):
    """Hypothesize regular triangles and squares from base segments of unknown visible fraction.
    Each coarse spatial / log-scale / polygon bin keeps its strongest structural evidence.
    """
    cell=max(14,h//42)
    mw=w//cell+1;mh=h//cell+1
    pool=np.zeros((2,4,mh,mw,8),np.float32)
    tmin=.033*h;tmax=.45*h
    ratios=(.955,1.025,1.10,1.185,1.28,1.40,1.54,1.72,1.94,2.20,2.57,3.10)
    for i in range(len(lines)):
        xm,ym,ox,oy,l,channel=lines[i]
        if l<max(16.,.019*h) or l>1.1*tmax:continue
        # Universal coarse screen gate. Full width available except near margins.
        for n in (3,4):
            ca=-.5 if n==3 else 0.
            sa=.8660254037844386 if n==3 else 1.
            ap=.288675134594813 if n==3 else .5
            for direction in (-1,1):
                dx=direction*ox;dy=direction*oy
                angle=math.atan2(dy,dx)*BINS/math.pi
                k0=int(math.floor(angle+.5))%BINS
                for r in ratios:
                    s=r*l
                    if s<tmin:continue
                    if s>tmax:break
                    if l>130 and r>2.55:break
                    cs=s/CELL; width=max(1.35,cs*.029)
                    d=ap*cs
                    count=max(0,int(math.ceil((.5*(1.-1./r)+.012)/.068)))
                    for j in range(-count,count+1):
                        shift=j*.062*cs
                        x=xm/CELL+dx*shift-dy*d
                        y=ym/CELL+dy*shift+dx*d
                        if x<0 or y<0 or x*CELL>=w or y*CELL>=h:continue
                        # Sample each non-seed edge. One interrupted edge is allowed.
                        ex=dx;ey=dy;ss=0.;small=1.e8;good=0
                        for side in range(1,n):
                            ex,ey=ca*ex-sa*ey,sa*ex+ca*ey
                            b=(k0+side*(12 if n==3 else 9))%BINS
                            mx=x+ey*d;my=y-ex*d
                            score=0.
                            for z in range(-3,4):
                                q=cs*z*.135
                                score+=align(v,b,mx+q*ex,my+q*ey,ex,ey,width)
                            if score>350:good+=1
                            ss+=score;small=min(small,score)
                            if side==2 and good==0:break
                        if good<n-2:continue
                        val=((ss/(n-1)*.81+.19*small)/1785)*(.82+.18/r)
                        if val<.18:continue
                        band=0 if s<.074*h else (1 if s<.145*h else (2 if s<.25*h else 3))
                        row=pool[n-3,band,int(y*CELL/cell),int(x*CELL/cell)]
                        if val>row[0]:
                            row[0]=val;row[1]=x*CELL;row[2]=y*CELL;row[3]=dx;row[4]=dy;row[5]=s;row[6]=n;row[7]=channel
    a=pool.reshape(-1,8)
    return a[a[:,0]>.18]

def shortlist(lines,w,h,nmax=180):
    field=create_field(lines,w,h)
    hypotheses=seeds(lines,field,w,h)
    batches=[]
    for n in (3,4):
        selected=hypotheses[hypotheses[:,6]==n]
        if not len(selected):continue
        selected=selected[np.argsort(-selected[:,0],kind='stable')[:nmax]]
        batches.append(selected)
    return (np.vstack(batches) if batches else np.empty((0,8),'f')),field
