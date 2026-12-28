"""Photometric normalization using only shared image features, before matching the rim."""
import cv2 as cv
import numpy as np
import math
from motion6 import fit

def tone(im,alpha,beta):
    lut=np.rint(np.clip(np.arange(256)*alpha+beta,0,255)).astype('u1')
    return cv.LUT(im,lut)
def sample_grey(im,p):
    return cv.remap(cv.GaussianBlur(im,(5,5),1.20),p.astype('f').reshape(-1,1,2),None,
        cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101).reshape(-1).astype(float)

def calibrate(g1,g2,principal):
    # Intensity statistics give a loose initial exposure adjustment for optical flow only.
    intervals=[10,25,50,75,90]
    q,r=(np.percentile(im[::8,::8],intervals) for im in (g1,g2))
    a=np.clip((q[-1]-q[0])/max(20.,r[-1]-r[0]),.7,1.4)
    b=np.clip(np.median(q-a*r),-40,40)
    adjusted=tone(g2,a,b) if np.median(np.abs(q-r))>6. else g2
    solution=fit(g1,adjusted,principal,True)
    if solution is None:return None,g2
    result,p,t,w,mask,ratios=solution
    # Only matched features with consistent displacement direction and valid exposure
    x=sample_grey(g2,t[mask]);y=sample_grey(g1,p[mask])
    ww=w[mask]*((x>7)&(x<248)&(y>7)&(y<248))
    affine=np.array([a,b])
    if ww.sum()>15:
        z=np.stack([x,np.ones_like(x)],axis=1)
        # Robust least squares with a weak preference for unchanged exposure.
        prior=np.array([[20**2,0.],[0.,.01]])
        for sigma in (16.,8.,5.,3.,2.):
            wt=ww/(1.+((y-z@affine)/sigma)**2)
            h=(z.T*wt)@z+prior
            affine=np.linalg.solve(h,(z.T*wt)@y+prior[:,0])
    gain=float(affine[0]);bias=float(affine[1])
    residual=float(np.median(np.abs(y-x*gain-bias)))
    if not .5<gain<1.9 or abs(bias)>65:return None,g2
    result.update(gain=gain,bias=bias,tone_mad=residual)
    if abs(bias)<1.5 and abs(1.-gain)<.014:return result,g2
    return result,tone(g2,gain,bias)
