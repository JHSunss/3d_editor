"""Handwritten geometry / appearance checks, single-frame, no trained weights."""
import numpy as np
import math
from numba import njit
from lines import BINS,CELL,vs

@njit(cache=True,nogil=True)
def refine_hulls(hyp,field):
    # Fit the common center and apothem to the n parallel edge offsets, then remeasure.
    out=np.zeros((len(hyp),18),np.float32)
    for i in range(len(hyp)):
        v=hyp[i]
        n=int(v[6]);cx=v[1]/CELL;cy=v[2]/CELL;side=v[5]/CELL
        ca=-.5 if n==3 else 0.;sa=.8660254037844386 if n==3 else 1.
        ratio=.288675134594813 if n==3 else .5
        k=int(math.floor(math.atan2(v[4],v[3])*BINS/math.pi+.5))
        for stage in range(2):
            ex=v[3];ey=v[4];ap=side*ratio
            xx=0.;yy=0.;da=0.;sm=0.;weak=1.;allmax=0.;pen=0.;broad=0.;pair=0.
            for j in range(n):
                b=(k+j*(12 if n==3 else 9))%BINS
                mx=cx+ey*ap;my=cy-ex*ap
                best=-1.e6;bestq=0;peak=0.;second=0.;mean=0.
                spread=max(2.2,(.085 if stage==0 else .041)*side)
                half=int(math.ceil(spread))
                for q in range(-half,half+1):
                    local=0.
                    for l in range(-10,11):
                        u=side*l*.043
                        local+=vs(field,b,mx+ex*u+ey*q,my+ey*u-ex*q)
                    local/=5355.
                    val=local-.22*abs(q)/spread
                    mean+=local
                    if val>best:
                        best=val;bestq=q;peak=local
                if stage==1:
                    for q in (-1,1):
                        check=0.
                        for l in range(-7,8):
                            u=side*l*.06
                            t=q*max(3.,.046*side)+bestq
                            check+=vs(field,b,mx+ex*u+ey*t,my+ey*u-ex*t)
                        second=max(second,check/3825.)
                xx+=ey*bestq;yy-=ex*bestq;da+=bestq
                pen+=abs(bestq)/spread;weak=min(weak,best);sm+=best;allmax+=peak
                broad+=mean/(2*half+1);pair+=second
                ex,ey=ca*ex-sa*ey,sa*ex+ca*ey
            cx+=xx*2./n;cy+=yy*2./n;side+=da/(n*ratio)
            if stage==0:
                out[i,8]=sm/n;out[i,9]=weak;out[i,10]=pen/n;out[i,11]=broad/n
            else:
                out[i,12]=sm/n;out[i,13]=weak;out[i,14]=pen/n;out[i,15]=broad/n;out[i,16]=pair/n;out[i,17]=allmax/n
        out[i,0]=v[0];out[i,1]=cx*CELL;out[i,2]=cy*CELL;out[i,3]=v[3];out[i,4]=v[4]
        out[i,5]=side*CELL;out[i,6]=n;out[i,7]=v[7]
    return out

@njit(cache=True,nogil=True)
def context_features(polys,lines):
    """Interior lattice activity, direction diversity, surrounding hardware and projected steelwork."""
    result=np.zeros((len(polys),18),np.float32)
    for k in range(len(polys)):
        p=polys[k];cx=p[1];cy=p[2];ox=p[3];oy=p[4];s=p[5];n=int(p[6])
        if s<=1.:continue
        ratio=.288675134594813 if n==3 else .5
        da1=1./(s*s);inv=1./s
        # Rotate screen offsets into the frame of the first edge.
        edges=np.zeros(3,np.float64);rep=np.zeros(3,np.float64)
        ins=0.;d2=0.;t2=0.;d4=0.;t4=0.;insidecount=0.
        off=0.;out=0.;tall=0.;one=0.;cross=0.;allang=0.;chrom=0.;inchrom=0.;direct=0.;inn=0.
        far=0.;infl=0.;sparsity=0.
        for j in range(len(lines)):
            x=lines[j,0]-cx;y=lines[j,1]-cy
            if abs(x)>1.60*s or abs(y)>1.60*s:continue
            r2=(x*x+y*y)*da1
            if r2>2.56:continue
            l=lines[j,4]*inv
            if l>2.:continue
            dx=lines[j,2];dy=lines[j,3]
            a=dx*ox+dy*oy;b=dy*ox-dx*oy
            # Distance outside the closest supporting half-plane, in units of side length.
            u=(x*ox+y*oy)*inv;v=(y*ox-x*oy)*inv
            if n==3:
                loc=max(-v,.5*v+.8660254*abs(u))
                d0=abs(b);d1=abs(.8660254*a+.5*b);d2a=abs(.8660254*a-.5*b)
                ori=0 if d0<d1 and d0<d2a else (1 if d1<d2a else 2)
                d=min(d0,d1,d2a)
            else:
                loc=max(abs(u),abs(v));ori=0 if abs(b)<abs(a) else 1;d=min(abs(a),abs(b))
            wt=min(1.,l);iscolor=lines[j,5]>.5
            if loc<ratio-.039 and l<1.1:
                if iscolor:inchrom+=wt
                else:
                    ins+=wt;insidecount+=1
                    co=a*a-b*b;si=2*a*b
                    d2+=co*wt;t2+=si*wt;d4+=(co*co-si*si)*wt;t4+=2*si*co*wt
                    if d<.11:inn+=wt
                    if loc<.7*ratio:infl+=wt
            elif loc<ratio+.36:
                if not iscolor and l<=1.2:out+=wt
            if r2<1.18:
                if not iscolor:
                    off+=wt
                    if l>.40:tall+=wt
                    if l>.125:one+=wt
                    if d>.19 and l>.1:cross+=wt
                else:chrom+=wt
                if d<.094 and l>.095:
                    ed=wt*(1.-4.*d)
                    edges[ori]+=ed
                    if loc<ratio+.16 and loc>ratio-.18:rep[ori]+=ed
                    if not iscolor:direct+=ed
                if d>.12:allang+=wt
                if l>.25 and d>.15:sparsity+=wt
            elif not iscolor:far+=wt
        div2=1.-min(1.,math.hypot(d2,t2)/max(.0001,ins))
        div4=1.-min(1.,math.hypot(d4,t4)/max(.0001,ins))
        area=.433 if n==3 else 1.
        q=result[k]
        q[0]=ins/area;q[1]=div2;q[2]=div4;q[3]=insidecount/area;q[4]=out;q[5]=off
        q[6]=min(edges[:(3 if n==3 else 2)]);q[7]=np.sum(edges);q[8]=min(rep[:(3 if n==3 else 2)])
        q[9]=np.sum(rep);q[10]=cross;q[11]=chrom;q[12]=inchrom/area;q[13]=inn/area;q[14]=infl/area
        q[15]=far;q[16]=direct;q[17]=sparsity
    return result

def features(lines,w,h):
    from lines import shortlist
    a,field=shortlist(lines,w,h)
    b=refine_hulls(a,field)
    c=context_features(b,lines)
    return np.hstack([b,c])

FIELDS='seed x y cos sin side n channel pre preweak prepen preb avg weak pen broad pair peak inside div2 div4 qty outer total oriMin oriSum repMin repSum cross chrom chromIn parIn inner far orient sparse'.split()
