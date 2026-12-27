"""Estimate the image expansion center of a two-frame translation.
No height, ground model, realized motion or station identity is used.
Camera rotation between frames is assumed to have been removed.
"""
import math
import cv2 as cv
import numpy as np

def tracks(g1,g2):
    a=cv.resize(g1,None,fx=.5,fy=.5,interpolation=cv.INTER_AREA)
    z=cv.resize(g2,None,fx=.5,fy=.5,interpolation=cv.INTER_AREA)
    # A thin rim has many corners. Impose spatial diversity before tracking.
    p=cv.goodFeaturesToTrack(a,700,.005,13.,blockSize=5)
    if p is None or len(p)<12:return np.empty((0,2)),np.empty((0,2)),np.empty(0)
    p=p.reshape(-1,2)
    opt=dict(winSize=(17,17),maxLevel=3,criteria=(cv.TERM_CRITERIA_EPS|cv.TERM_CRITERIA_COUNT,21,.025))
    q,ok,err=cv.calcOpticalFlowPyrLK(a,z,p,None,**opt)
    back,cross,_=cv.calcOpticalFlowPyrLK(z,a,q,p.copy(),flags=cv.OPTFLOW_USE_INITIAL_FLOW,
          winSize=(17,17),maxLevel=0,criteria=opt['criteria'])
    fb=np.linalg.norm(back-p,axis=1)
    mask=(ok[:,0]>0)&(cross[:,0]>0)&(fb<1.1)&(err[:,0]<28.)&np.isfinite(q).all(1)
    # LK does not define its error for rejected tracks.
    weight=1./(1.+(fb[mask]/.45)**2+(err[mask,0]/17.)**2)
    return p[mask].astype(float)*2+.5,q[mask].astype(float)*2+.5,weight.astype(float)

def radial(p,q,w,anchor,initial=10.,iterations=14):
    e=anchor.astype(float).copy()
    d=p-q
    for j in range(iterations):
        v=p-e;radius=np.maximum(1.,np.linalg.norm(v,axis=1))
        scale=(d*v).sum(1)/radius**2
        valid=(scale>.004)&(scale<.8)&(radius>42.)
        normal=np.c_[v[:,1],-v[:,0]]/radius[:,None]
        r=(d*normal).sum(1)
        sigma=max(.44,initial*.67**j)
        wt=w*valid/(1.+(r/sigma)**2)
        if j<3:wt*=1./(1.+(scale/.29)**2)
        b=normal*scale[:,None]
        matrix=(b.T*wt)@b
        step=-np.linalg.solve(matrix+np.eye(2)*1e-6,(b.T*wt)@r)
        e+=step
        if sigma<=.45 and np.linalg.norm(step)<.001:break
    return e,scale,r,wt,matrix

def fit(g1,g2,principal,verbose=False):
    p,q,w=tracks(g1,g2)
    if len(p)<15:return None
    e,scale,r,wt,mat=radial(p,q,w,principal)
    ok=(wt>.15)&(abs(r)<.9)
    n=int(ok.sum())
    if n<10:return None
    weights=wt[ok];sp=np.linalg.eigvalsh(mat)
    density=float(sp[0]/(sp[1]+.000001))
    mad=float(np.median(np.abs(r[ok])))
    err=max(.18,1.4826*mad)/math.sqrt(max(.00001,sp[0]))
    result=dict(fx0=float(e[0]),fy0=float(e[1]),ngood=n,nall=len(p),spread=density,
        med=mad,unc=float(err),frac=float(n/len(p)),dominant=float(np.median(scale[ok])))
    if verbose:return result,p,q,w,ok,scale
    return result
