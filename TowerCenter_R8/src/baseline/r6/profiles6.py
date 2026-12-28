"""Radially constrained multi-band matching for a user-selected polygon.
All of the samples are image-domain, independent of station identity and physical size.
"""
import math
import numpy as np
import cv2 as cv

def polygon(box):
    n=box['n']
    a=box['theta']-np.pi/2.-np.pi/n+np.arange(n)*2*np.pi/n
    return np.array([box['u'],box['v']])+np.c_[np.cos(a),np.sin(a)]*(box['side']/(2*np.sin(np.pi/n)))

def strips(box,along=64,across=13,width=.034):
    v=polygon(box);z=np.roll(v,-1,0);diff=z-v
    t=np.linspace(-.495,.495,along)
    b=np.linspace(-width,width,across)
    return ((z+v)[:,None,None,:]*.5+diff[:,None,None,:]*t[None,:,None,None]+
             (diff[:,::-1]*[1,-1])[:,None,None,:]*b[None,None,:,None]).astype('f')

def sample(im,pos):
    return cv.remap(im,pos,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)

def points(x,d):
    return x.reshape(x.shape[0],-1,16,d)

def sum2(q):return np.sum(q,axis=(-2,-1))

def dot(a,b):
    return np.einsum('mijk,nijk->mni',a,b,optimize=False)[0]

def corr(a,b,eps,subtract=True):
    n=a.shape[2]*a.shape[3]
    ab=dot(a,b);aa=sum2(a*a);bb=sum2(b*b)
    if subtract:
        x=sum2(a);y=sum2(b)
        ab-=x*y/n;aa-=x*x/n;bb-=y*y/n
    return ab/np.sqrt(np.maximum(eps*n,aa+eps*n)*np.maximum(eps*n,bb+eps*n))

def robust(q):
    z=np.sort(q,axis=1)
    return .74*np.mean(z[:,2:-1],axis=1)+.26*np.mean(q,axis=1)
def pooled(q):
    return np.mean(q,axis=1)

class Profile:
    names=('center','wide','edge','saturated','absolute','patch','pole','side','vertex')
    def __init__(self,a,b,box,focus):
        self.v=polygon(box)
        self.n=box['n'];self.width=box['side']
        p=strips(box)
        h,w=a.shape
        self.focus=np.float32(focus);self.delta=(p-self.focus).reshape(-1,2)
        self.frame=cv.GaussianBlur(b,(3,3),.61)
        first=cv.GaussianBlur(a,(5,5),.84)
        self.x=points(sample(first,p.reshape(1,-1,2)).astype('f')-128.,13)
        self.good=((p[...,0]>=1)&(p[...,0]<=w-2)&(p[...,1]>=1)&(p[...,1]<=h-2)).reshape(-1,16*13).mean(1)>.9
        # Most clipped strips are excluded altogether. No information about occlusion is supplied.
        self.simple=bool(self.good.all())
        self.steps=np.linspace(.11,.989,227,endpoint=True).astype('f')
    def coords(self,k):return self.focus+self.delta[None]*np.asarray(k,'f')[:,None,None]
    def compute(self,k,details=False):
        p=self.coords(k)
        x=self.x;y=points(sample(self.frame,p).astype('f')-128.,13)
        mid=corr(x[...,2:-2],y[...,2:-2],20.)
        full=corr(x,y,20.)
        def derivative(z):
            return np.clip(z[...,3:]-z[...,:-3],-36.,36.)
        edge=corr(derivative(x),derivative(y),15.,False)
        def signed(z):
            return np.clip(z-z.mean(axis=(-2,-1),keepdims=True),-22.,22.)
        sat=corr(signed(x),signed(y),12.,False)
        diff=np.abs(x[...,2:-2]-y[...,2:-2])
        photo=1.-np.minimum(.05*diff,1.).mean(axis=(-2,-1))
        patch=.58*mid+.25*full+.17*edge
        if not self.simple:
            for v in (mid,full,edge,sat,photo,patch):v[:,~self.good]=0
        pole=patch.reshape(len(k),self.n,4)
        ends=pole[:,:,[0,-1]]
        adj=.5*(ends[:,:,0]+np.roll(ends[:,:,1],1,axis=1))
        side=2*np.sort(pole.mean(2),axis=1)[:,:2].mean(1)-np.mean(patch,1)
        vertex=np.sort(adj,axis=1)[:,-2:].mean(1)
        if details:
            # Evidence from every edge or vertex can be removed in turn for a stability test.
            # These partial scores are for consistency checking only.
            component=.55*photo+.25*edge+.10*sat+.10*patch
            byside=component.reshape(len(k),self.n,4).mean(2)
            loo=(byside.sum(1,keepdims=True)-byside)/(self.n-1)
            return np.array([robust(mid),robust(full),robust(edge),robust(sat),robust(photo),
                    pooled(patch),np.sort(patch,1)[:,-6:].mean(1),side,vertex]),patch,loo
        return np.array([robust(mid),robust(full),robust(edge),robust(sat),robust(photo),
                    pooled(patch),np.sort(patch,1)[:,-6:].mean(1),side,vertex]),patch
