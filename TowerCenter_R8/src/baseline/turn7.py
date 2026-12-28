"""Optional sensitivity study for inter-frame orientation mismatch.
No aircraft connection. Rotations in the pinhole camera coordinate basis are applied
by exact image homography (apart from sampling, missing borders and lens calibration).
"""
import numpy as np
import cv2 as cv
import math
from motion6 import tracks
from exposure6 import decorrelate

def matrix(pp,f):
    return np.array([[f,0,pp[0]],[0,f,pp[1]],[0,0,1]],float)
def rotation(omega):
    return cv.Rodrigues(np.radians(np.array(omega,dtype=float)))[0]
def rotvec(r):
    return np.degrees(cv.Rodrigues(r)[0].ravel())
def spin(im,pp,f,rot):
    K=matrix(pp,f)
    trans=K@rot@np.linalg.inv(K)
    return cv.warpPerspective(im,trans,(im.shape[1],im.shape[0]),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT,borderValue=(118,118,118))
def camera_points(p,pp,f):
    return np.c_[(p-pp)/f,np.ones(len(p))]
def project(rays,r,pp,f):
    q=rays@r.T
    return pp+f*q[:,:2]/q[:,2:3]

def surface(x,y,pp,f,tolerance=1.6):
    # A dominant horizontal plane under rotation and translation maps via K R S K^-1.
    # Normalize projected basis vectors and orthogonalize before applying a correction.
    if len(x)<25:return np.eye(3),np.zeros(len(x),bool),999.
    hh,inl=cv.findHomography(x,y,cv.RANSAC,tolerance,maxIters=1700,confidence=.999)
    if hh is None:return np.eye(3),np.zeros(len(x),bool),999.
    mask=inl.ravel().astype(bool)
    if mask.sum()<10:return np.eye(3),mask,999.
    K=matrix(pp,f)
    P=np.linalg.inv(K)@hh@K
    if P[2,2]<0:P=-P
    uv=P[:,:2]
    scale=np.sqrt(np.mean(np.sum(uv*uv,axis=0)))
    uv/=max(1.e-10,scale)
    raw=np.column_stack([uv,np.cross(uv[:,0],uv[:,1])])
    a,b,c=np.linalg.svd(raw)
    r=a@c
    if np.linalg.det(r)<.9:return np.eye(3),mask,999.
    return r,mask,float(np.linalg.norm(raw-r))

def radial_fit(x,y,w,pp,f,initial,full=False):
    # Angularly corrected points must move toward a common focus. Eliminate individual
    # point depths by using only the component perpendicular to that radial direction.
    Q=camera_points(y,pp,f);rot=initial.T.copy();e=np.float64(pp).copy()
    raw=np.eye(3)
    for j in range(18):
        t=project(Q,rot,pp,f)
        z=x-e;r=np.maximum(1,np.linalg.norm(z,axis=1))
        normal=np.c_[z[:,1],-z[:,0]]/r[:,None]
        shift=x-t
        residual=(shift*normal).sum(1)
        alpha=(shift*z).sum(1)/r**2
        valid=(r>55)&(alpha>.004)&(alpha<.70)
        sigma=max(.47,15.*.69**j)
        wt=w*valid/(1.+(residual/sigma)**2)
        a,b=(t-pp).T/f;u,v=normal.T
        turn=(u*b-v*a)
        camera=normal*alpha[:,None]
        if full:
            jac=np.c_[camera,u*a*b+v*(1.+b*b),-u*(1.+a*a)-v*a*b,turn]
        else:jac=np.c_[camera,turn]
        H=(jac.T*wt)@jac
        scale=1.e-6*np.eye(H.shape[0])
        if full:
            # Near-planar scenes make residual tilt and lateral translation hard to separate.
            # Stay near the plane solution along the weak directions.
            scale[2:4,2:4]+=np.eye(2)*.08
        rhs=(jac.T*wt)@residual
        if full:rhs[2:4]+=.08*f*cv.Rodrigues(rot@initial)[0].ravel()[:2]
        delta=-np.linalg.solve(H+scale,rhs)
        if not np.isfinite(delta).all():break
        e+=delta[:2]
        d=np.zeros(3)
        if full:d[:]=delta[2:]/f
        else:d[2]=delta[2]/f
        rot=cv.Rodrigues(d)[0]@rot
        if np.linalg.norm(e-pp)>f*.6 or np.linalg.norm(rotvec(rot))>6.:return initial,0,999.,e
        if sigma<=.48 and np.linalg.norm(delta)<.002:break
    inliers=(wt>.15)&(np.abs(residual)<1.)
    return rot.T,int(inliers.sum()),float(np.median(np.abs(residual[inliers]))) if inliers.any() else 999.,e

def estimates(first,second,pp,f):
    g1=cv.cvtColor(first,cv.COLOR_BGR2GRAY);g2=cv.cvtColor(second,cv.COLOR_BGR2GRAY)
    p,q,w=tracks(g1,g2)
    if len(p)<150:
        p2,q2,w2=tracks(decorrelate(g1),decorrelate(g2))
        if len(p2)>len(p):p,q,w=p2,q2,w2
    if len(p)<20:return None
    R,mask,norm=surface(p,q,pp,f)
    n=int(mask.sum());coverage=float(np.ptp(p[mask],axis=0).prod()/g1.size) if n>=10 else 0.
    if np.linalg.norm(rotvec(R))>5. or norm>.06:R=np.eye(3)
    roll,ns,err,ey=radial_fit(p,q,w,pp,f,np.eye(3),False)
    full,nf,sf,ef=radial_fit(p,q,w,pp,f,R,True)
    return dict(plane=R,yaw=roll,joint=full,plane_error=norm,plane_points=n,area=coverage,all_points=len(p),
           yaw_support=ns,joint_support=nf,yaw_residual=err,joint_residual=sf)
