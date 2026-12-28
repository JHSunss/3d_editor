"""Agreement, directional coverage and scale context of the unchanged R3 polygons."""
from numba import njit
import numpy as np
import math

@njit(nogil=True,cache=True)
def support(a):
    # Scratch: (x,y,side,alpha,order,support). Only geometry and blind line scores.
    n=len(a)
    poly=np.zeros((n,6),np.float32)
    for j in range(n):
        r=a[j];k=int(r[6])
        if k<3 or r[0]<=0:continue
        x=r[1]+r[52];y=r[2]+r[53]
        s=max(1.,r[5]+r[54]*(3.464101615 if k==3 else 2.))
        poly[j,0]=x;poly[j,1]=y;poly[j,2]=s
        poly[j,3]=math.atan2(r[4],r[3]);poly[j,4]=k
        poly[j,5]=max(.01,.67*r[12]+.19*r[13]+.14*r[16])
    v=np.zeros((n,13),np.float32)
    for i in range(n):
        x,y,s,th,k,val=poly[i]
        if k<3:continue
        inv=1./s
        exact=0.;near=0.;same=0.;weight=0.;best=0.;opp=0.;bigger=0.;smaller=0.
        aligned=0.;opposite=0.;multi=0.;broad=0.
        for j in range(n):
            if i==j:continue
            xx,yy,ss,az,n2,z=poly[j]
            if ss<1. or n2<3:continue
            u=(xx-x)*inv;l=(yy-y)*inv
            d2=u*u+l*l
            if d2>1.:continue
            rat=ss*inv
            if d2<.072 and .4<rat<1.8:
                broad+=min(1.,1.5*z)
                if k!=n2:opp=max(opp,z)
            if n2!=k:continue
            diff=az-th
            m=int(round(diff*k/(2*math.pi)))
            angle=abs(diff-m*2*math.pi/k)
            if angle>.15:continue
            if d2<.065 and .65<rat<1.42:
                near+=1
                q=max(.0,1.-angle/.18)
                if d2<.025 and .76<rat<1.28:
                    exact+=1.
                    same+=q*min(1.,z/.7)
                    best=max(z,best)
                    if m%int(k):multi=max(multi,z)
                weight+=q*z*z/(1.+d2*120.+(rat-1.)**2*24.)
            if 1.22<rat<2.2 and d2<.08*rat*rat:
                bigger=max(bigger,z)
            if .4<rat<.82 and d2<.10:
                smaller=max(smaller,z)
            if .50<rat<1.45 and d2<.16:aligned+=z
            if .025<d2<.40 and .6<rat<1.25:opposite=max(opposite,z)
        v[i,0]=exact;v[i,1]=near;v[i,2]=same;v[i,3]=weight;v[i,4]=best;v[i,5]=opp
        v[i,6]=bigger;v[i,7]=smaller;v[i,8]=aligned;v[i,9]=opposite;v[i,10]=multi;v[i,11]=broad
        # Signed clearance of the most clipped corner, relative to side (filled for generic widths externally).
        v[i,12]=s
    return v
def group_extra(matrix):
    return np.stack([support(z) for z in matrix])
if __name__=='__main__':
    from env4 import C,sys
    from corpus import load
    for arm in sys.argv[1:]:
        _,a=load(arm)
        print(arm,len(a),flush=True)
        np.save(C/'array_basic'/(arm+'_peers.npy'),group_extra(a))
