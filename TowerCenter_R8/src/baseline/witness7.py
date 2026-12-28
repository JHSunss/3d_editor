"""Visibility-aware local keypoint consistency for the optional paired-view workflow.
It never receives a site ID, camera height, true drift, a visibility mask, or a second click.
The marks used for confirmation are detected from the upper image itself.
"""
import numpy as np
import cv2 as cv
import math
from shape7 import center,polygon

def interest(im,b):
    s=b['side'];h,w=im.shape
    v=polygon(b);pad=int(max(16,.11*s))
    left,top=np.maximum(np.floor(v.min(0)-pad).astype(int),[0,0])
    right,bot=np.minimum(np.ceil(v.max(0)+pad).astype(int),[w,h])
    if right-left<10 or bot-top<10:return None
    roi=im[top:bot,left:right];mask=np.zeros_like(roi)
    cv.polylines(mask,[np.rint(v-[left,top]).astype('i4')],True,255,int(np.clip(.153*s,10,50)),cv.LINE_8)
    corners=cv.goodFeaturesToTrack(roi,100,.012,minDistance=np.clip(s*.043,4.5,13.0),mask=mask,blockSize=5)
    if corners is None:return None
    return corners.reshape(-1,2)+[left,top]
def normalize(arr):
    z=arr-arr.mean(-1,keepdims=True)
    var=(z*z).mean(-1)
    return z/np.sqrt(var[...,None]+6.),var
def measure(first,second,b,pp,f,dz,pred,details=False):
    def missing():return dict(points=0,features=0,span=0.,feature_sides=0,scatter=None,delta=None,peak=None,pixel_gap=None)
    if not pred.get('inverse_k'):return missing()
    high=cv.GaussianBlur(cv.cvtColor(second,cv.COLOR_BGR2GRAY),(3,3),.64)
    pts=interest(high,b)
    if pts is None:return missing()
    h,w=high.shape
    low=cv.GaussianBlur(cv.cvtColor(first,cv.COLOR_BGR2GRAY),(5,5),.85)
    e=pp-np.array([pred['move_x'],pred['move_y']])*f/dz
    radius=np.linalg.norm(pts-e,axis=1)
    scale=pred['inverse_k']
    c=center(b);size=b['side']
    window=float(np.clip(size*.034,3.75,8.))
    y,x=np.mgrid[-4:5,-4:5];patch=np.stack([x.ravel(),y.ravel()],1)*(window/4.)
    below=e+(pts-e)/scale
    def inside(x,pad):
        return np.all((x>=pad)&(x<np.array([w,h])-pad-1),axis=1)
    keep=inside(pts,window)&inside(below,window/scale)&(radius>25.)
    pts=pts[keep];radius=radius[keep];below=below[keep]
    if len(pts)<4:return missing()
    g=pts[:,None,:]+patch[None]
    t=normalize(cv.remap(high,g.astype('f'),None,cv.INTER_LINEAR).astype('f'))
    # Search for each corner along its own line through the estimated expansion center.
    # Include displacements much larger than the subpixel range of a good match.
    dx=np.r_[np.arange(-42,-10,2.),np.arange(-10,10.1,.5),np.arange(12.,44.,2.)]
    inv=1./scale+dx[None,:]/radius[:,None]
    test=e+(pts-e)[:,None,:]*inv[:,:,None]
    valid=np.all((test>=window*inv[:,:,None])&(test<np.array([w,h])-1-window*inv[:,:,None]),axis=2)&(inv>1.01)
    probe=e+(g-e)[:,None,:,:]*inv[:,:,None,None]
    bank=cv.remap(low,probe.astype('f').reshape(len(pts)*len(dx),-1,2),None,cv.INTER_LINEAR)
    val,_=normalize(bank.reshape(len(pts),len(dx),-1).astype('f'))
    corr=np.einsum('ij,ikj->ik',t[0],val)/len(patch)
    corr=np.where(valid,corr,-1.)
    idx=corr.argmax(1);ix=np.arange(len(pts))
    best=corr[ix,idx];offset=dx[idx]
    baseline=dz*np.linalg.norm(c-pp)/f
    radial=baseline*inv/np.maximum(.001,inv-1.)
    pred_r=baseline/(1.-scale)
    gap=best-np.where((np.abs(radial-radial[ix,idx,None])>.17)&(np.abs(dx[None,:]-offset[:,None])>=3.),corr,-1.).max(1)
    error=radial[ix,idx]-pred_r
    good=(t[1]>30.)&(best>=.74)&(gap>=.065)&(np.abs(error)<=.13)
    v=polygon(b);ends=np.roll(v,-1,axis=0)-v
    disp=pts[:,None,:]-v[None]
    alpha=np.clip(np.sum(disp*ends[None],axis=2)/(size*size),0.,1.)
    dist=np.linalg.norm(disp-alpha[:,:,None]*ends[None],axis=2)
    edge=np.argmin(dist,axis=1)
    n=int(good.sum())
    span=float(np.max(np.linalg.norm(pts[good,None]-pts[None,good],axis=-1))/size) if n>1 else 0.
    used=int(len(np.unique(edge[good])))
    obs=dict(points=len(pts),features=n,span=span,feature_sides=used,
        scatter=float(np.median(np.abs(error[good]))) if n else None,
        delta=float(np.median(error[good])) if n else None,peak=float(np.median(best[good])) if n else None,
        pixel_gap=float(np.median(gap[good])) if n else None)
    if details:obs['evidence']=dict(pts=pts,below=below,fit=test[ix,idx],good=good,peaks=best,steps=offset,
              edges=edge,gap=gap,disparity_error=error)
    return obs
