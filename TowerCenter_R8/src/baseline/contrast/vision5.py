"""Only pixels, first chosen polygon, intrinsics and observed relative motion.
This module has no renderer, file I/O, site identity, scene coordinates or true distance."""
import cv2 as cv
import numpy as np
import math

def center(box):return np.array([box['u'],box['v']],dtype=float)
def verts(box):
    n=box['n']
    a=box['theta']-math.pi/2-math.pi/n+np.arange(n)*2*math.pi/n
    return center(box)+np.stack([np.cos(a),np.sin(a)],1)*box['side']/(2*math.sin(math.pi/n))
def grey(im):
    return cv.GaussianBlur(cv.cvtColor(im,cv.COLOR_BGR2GRAY),(3,3),.60)
def strip(box,samples=96,lines=17,band=.08):
    # Grid around the automatically detected upper-frame lines. No target length in metres.
    pts=verts(box)
    tangent=np.roll(pts,-1,axis=0)-pts
    mid=(np.roll(pts,-1,axis=0)+pts)/2
    normal=tangent[:,::-1]*[1,-1]
    x=np.linspace(-.495,.495,samples)
    y=np.linspace(-band,band,lines)
    coords=mid[:,None,None,:]+tangent[:,None,None,:]*x[None,None,:,None]+normal[:,None,None,:]*y[None,:,None,None]
    return coords.astype('f')
def extract(im,coords):
    # coords may contain a bank of sampling scales
    shape=coords.shape[:-1]
    xy=coords.reshape(-1,coords.shape[-2],2)
    sampled=cv.remap(im,xy,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
    return sampled.reshape(shape)
def normalized(p):
    # Brightness-normalized cross correlation on 4 strips per edge.
    ns,l,n=p.shape[-3:]
    q=p.reshape((-1,ns,l,4,n//4)).transpose(0,1,3,2,4).reshape(-1,ns*4,l*n//4).astype('f')
    q-=np.mean(q,axis=2,keepdims=True)
    q/=np.sqrt(np.sum(q*q,axis=2,keepdims=True)+20*q.shape[2])
    return q
def ratio_search(im1,im2,box,principal,band=.08):
    a,b=grey(im1),grey(im2)
    p=strip(box,96,17,band)
    ref=normalized(extract(a,p))
    center=np.float32(principal)
    d=p-center
    def match(scales):
        xy=center+d[None]*np.asarray(scales,'f')[:,None,None,None,None]
        v=normalized(extract(b,xy))
        co=np.sum(v*ref,axis=2)
        # Trim extreme patch scores for foreground equipment, holes and occlusion.
        z=np.sort(co,axis=1)
        score=.70*np.mean(z[:,2:-1],axis=1)+.30*np.mean(z,axis=1)
        return score,co
    coarse=np.arange(.10,.991,.005)
    raw,curve=match(coarse)
    top=int(raw.argmax())
    seed=coarse[top]
    fine=seed+np.arange(-24,25)*.00025
    vals,co=match(fine);j=int(vals.argmax())
    ratio=float(fine[j])
    alt=float(raw[np.abs(coarse-ratio)>.05].max())
    patches=co[j]
    side=patches.reshape(-1,4).mean(1)
    return dict(ratio=ratio,score=float(vals[j]),gap=float(vals[j]-alt),weak=float(np.min(side)),
        fraction=float(np.mean(patches>.20)),agree=float(np.mean(np.abs(coarse[curve.argmax(0)]-ratio)<.035)))
def dual(im1,im2,box,principal,f,dh,band=.08):
    q=ratio_search(im1,im2,box,principal,band)
    r=q['ratio'];H=float(dh*r/(1.-r));a=(center(box)-principal)/f
    q.update(hat_h=H,ex=float(a[0]*H),ey=float(a[1]*H))
    return q

def tile(im,c,s,window):
    # Common orientation, no digital zoom. Canonicalize to fixed pixels per side.
    grid=np.array([[1./s,0,c[0]-window/s],[0,1./s,c[1]-window/s]],'f')
    return cv.warpAffine(im,grid,(window*2+1,window*2+1),flags=cv.WARP_INVERSE_MAP|cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
def texture(crop):
    x=cv.cvtColor(crop,cv.COLOR_BGR2GRAY).astype('f')
    hi=cv.GaussianBlur(x,(5,5),.7)-cv.GaussianBlur(x,(0,0),3.)
    return np.clip(hi,-48.,48.)
def parabolic(corr,x,y):
    if x<1 or y<1 or x>=corr.shape[1]-1 or y>=corr.shape[0]-1:return np.zeros(2)
    c=corr[y,x]
    def vertex(l,r):return np.clip(.5*(l-r)/min(-1e-7,l+r-2*c),-.7,.7)
    return np.array([vertex(corr[y,x-1],corr[y,x+1]),vertex(corr[y-1,x],corr[y+1,x])])

class Translation:
    """Track the first rim by its own image texture. Positions are in the original camera pixels."""
    def __init__(self,im,box,canonical=106):
        self.p=center(box)
        self.side=box['side'];s=min(1.25,canonical/self.side)
        self.s=s;radius=int(math.ceil(self.side*.77*s))
        self.radius=radius
        crop=tile(im,self.p,s,radius+12)
        a=texture(crop)[12:-12,12:-12].copy()
        mask=np.zeros_like(a)
        pts=np.asarray(np.round((verts(box)-self.p)*s+radius),'i4')
        cv.polylines(mask,[pts],True,1.,max(7,round(.13*self.side*s)),cv.LINE_8)
        mask=cv.GaussianBlur(mask,(7,7),1.75)
        # Do not match reflected pixels at the edge of the image.
        xx=(np.arange(len(a))-radius)/s
        width=im.shape[1];height=im.shape[0]
        mask[:,(xx+self.p[0]<3)|(xx+self.p[0]>=width-3)]=0
        mask[(xx+self.p[1]<3)|(xx+self.p[1]>=height-3),:]=0
        self.weight=mask;self.tem=a*mask
        self.energy=float(np.sum(self.tem*a))
    def locate(self,im,prior,span):
        s=self.s;radius=self.radius
        k=min(283,max(12,int(math.ceil(span*s))))
        patch=tile(im,prior,s,radius+k+12)
        search=texture(patch)[12:-12,12:-12].copy()
        n=cv.matchTemplate(search,self.tem,cv.TM_CCORR)
        d=cv.matchTemplate(search*search,self.weight,cv.TM_CCORR)
        corr=n/np.sqrt(np.maximum(d,1.)*max(self.energy,1.))
        _,best,_,ij=cv.minMaxLoc(corr);x,y=ij
        delta=(np.array(ij)+parabolic(corr,x,y)-k)/s
        u=prior+delta
        cv.circle(corr,ij,max(6,round(.072*self.side*s)),-2.,-1)
        alt=float(corr.max())
        return u,dict(best=float(best),margin=float(best-alt),border=min(x,y,2*k-x,2*k-y)<2)
