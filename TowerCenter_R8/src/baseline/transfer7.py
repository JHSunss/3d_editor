"""Paired-view option. One selected outline in the upper frame is brought to
the first camera using radial image evidence, then checked with the unchanged R6 solver.
This file knows no station, gauge, exact shift, pose labels or true altitude.
"""
import math
import numpy as np
import cv2 as cv
from exposure6 import calibrate_pair
from profiles6 import Profile
from matcher6 import combine
from final6 import locate as forward
from shape7 import shape,create,center,polygon

def projected(b,focus,k):
    p=np.asarray(focus,float)
    return create(b,'reverse',p+(center(b)-p)/k,side=b['side']/k)

def normalized(z):
    x=z.mean((-2,-1),keepdims=True)
    y=z-x
    return y/np.sqrt((y*y).sum((-2,-1),keepdims=True)+20.*z.shape[-1]*z.shape[-2])

def raw_peak(first,upper,box,pp,f,dz,obs=None,details=False):
    # A genuine second-frame choice requires inverse (magnifying) resampling.
    g1=cv.cvtColor(first,cv.COLOR_BGR2GRAY)
    if obs is None:
        motion,g2=calibrate_pair(g1,cv.cvtColor(upper,cv.COLOR_BGR2GRAY),pp)
    else:motion,g2=obs
    if motion is None:return None
    e=np.array([motion['fx0'],motion['fy0']])
    ref=Profile(g2,g1,box,e)
    h,w=first.shape[:2]
    S=ref.n*4
    def compute(k):
        gk=(1./k).astype('f')
        pts=ref.coords(gk).reshape(len(k),S,16,13,2)
        valid=((pts[...,0]>=1.)&(pts[...,0]<w-2.)&(pts[...,1]>=1.)&(pts[...,1]<h-2.)).mean((2,3))
        vis=(valid>=.88)&ref.good
        bank,patch,loo=ref.compute(gk,True)
        # Remove reflected out-of-image segments before scoring a partial contour.
        sides=loo.sum(1,keepdims=True)-(ref.n-1)*loo
        value=combine(bank)
        full=vis.all(1)
        if not full.all():
            a=ref.x;b=cv.remap(ref.frame,pts.reshape(len(k),-1,2),None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE).reshape(len(k),S,16,13).astype('f')-128.
            photo=1.-np.minimum(.05*np.abs(a[...,2:-2]-b[...,2:-2]),1.).mean((-1,-2))
            dx=np.clip(a[...,3:]-a[...,:-3],-36,36)
            dy=np.clip(b[...,3:]-b[...,:-3],-36,36)
            edge=(dx*dy).sum((-1,-2))/np.sqrt(((dx*dx).sum((-1,-2))+2400.)*((dy*dy).sum((-1,-2))+2400.))
            component=.55*photo+.25*edge+.20*patch
            mask=vis.astype('f')
            core=(mask*component).sum(1)/np.maximum(1,mask.sum(1))
            partial=core*(.57+.43*mask.mean(1))
            value=np.where(full,value,np.where(mask.sum(1)>=4,partial,-1.))
        return np.asarray(value),vis,patch
    steps=ref.steps
    curve,vis,patch=compute(steps)
    selected=[]
    for j in np.argsort(-curve):
        if all(abs(steps[j]-x)>.018 for x in selected):selected.append(steps[j])
        if len(selected)>=3:break
    fine=np.clip(np.ravel(np.array(selected)[:,None]+.00035*np.arange(-14,15)),.11,.99)
    val,fvis,fpatch=compute(fine)
    kset=np.r_[steps,fine]
    sc=np.r_[curve,val];use=np.r_[vis,fvis];seg=np.r_[patch,fpatch]
    idx=sc.argmax();ratio=float(kset[idx])
    guessed=projected(box,e,ratio)
    xy=(center(guessed)-pp)*ratio*dz/((1.-ratio)*f)
    distance=dz*np.linalg.norm(center(box)-pp)/f/(1.-kset)
    alt=float(sc[abs(distance-distance[idx])>.30].max(initial=0.))
    n=box['n'];good=use[idx]&(seg[idx]>.16)
    result=dict(k=ratio,score=float(sc[idx]),gap=float(sc[idx]-alt),segments=int(use[idx].sum()),
        votes=int(good.sum()),sides=int(np.sum(good.reshape(n,4).sum(1)>=2)),lift=guessed,xy=xy,
        fx0=e[0],fy0=e[1],unc=motion['unc'],tracks=motion['ngood'])
    if details:result['curve']=(kset,sc)
    return result

def reverse(first,upper,box,pp,f,dz,details=False):
    p=raw_peak(first,upper,box,pp,f,dz)
    if p is None:return dict(accepted=False,reason='inverse_motion')
    forward6=forward(first,upper,shape(p['lift']),pp,f,dz)
    out=dict(**forward6)
    dist=None
    if 'ex' in forward6:dist=float(np.linalg.norm(p['xy']-[forward6['ex'],forward6['ey']]))
    out.update(inverse_k=p['k'],inverse_score=p['score'],inverse_gap=p['gap'],inverse_segments=p['segments'],
        inverse_votes=p['votes'],inverse_sides=p['sides'],inverse_x=float(p['xy'][0]),inverse_y=float(p['xy'][1]),
        loop_m=dist,base_reason=forward6['reason'],lift_u=p['lift']['u'],lift_v=p['lift']['v'],lift_s=p['lift']['side'])
    if out['accepted']:
        if p['score']<.28 or p['votes']<4 or p['sides']<2:
            out.update(accepted=False,reason='inverse_support')
        elif p['gap']<.02:out.update(accepted=False,reason='inverse_rival')
        elif dist is None or dist>.14:out.update(accepted=False,reason='inverse_loop')
    return out
