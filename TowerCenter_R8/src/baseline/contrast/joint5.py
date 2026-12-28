"""Supplementary image registration: scale plus free 2-D translation, no camera lateral reading.
Same single choice and relative Z as in the locked primary test."""
from vision5 import center,verts,tile,strip,grey,normalized,extract
from rim import score_signals
import cv2 as cv
import numpy as np
import math

def feature(patch):
    # local contrast in luminance and a color opponent channel
    y=cv.cvtColor(patch,cv.COLOR_BGR2GRAY).astype('f')
    chrom=cv.transform(patch,np.array([[.7,0.,-.7,128]],'f')).astype('f')
    f=np.stack((y,chrom),axis=2)
    return np.clip(cv.GaussianBlur(f,(3,3),.63)-cv.GaussianBlur(f,(0,0),3.2),-40.,40.)

def similarity_map(signal,weighted,weight,energy):
    a=cv.matchTemplate(signal,weighted,cv.TM_CCORR)
    b=cv.matchTemplate(signal*signal,weight,cv.TM_CCORR)
    ans=a/np.sqrt(np.maximum(b,1.)*max(1.,energy))
    return ans

class Model:
    def __init__(self,im,box):
        self.center=center(box);self.side=box['side']
        side=78.
        self.mag=side/box['side']
        radius=int(side*.75);self.radius=radius
        x=feature(tile(im,self.center,self.mag,radius+9))[9:-9,9:-9].copy()
        coords=np.rint((verts(box)-self.center)*self.mag+radius).astype('i4')
        w=np.zeros(x.shape[:2],'f')
        cv.polylines(w,[coords],True,1.,8)
        w=cv.GaussianBlur(w,(7,7),1.6)
        l=(np.arange(len(x))-radius)/self.mag
        h,width=im.shape[:2]
        w[:,(l+self.center[0]<3)|(l+self.center[0]>width-3)]=0
        w[(l+self.center[1]<3)|(l+self.center[1]>h-3),:]=0
        self.w=np.repeat(w[:,:,None],2,axis=2)
        self.weighted=self.w*x
        self.energy=float((self.weighted*x).sum())
        self.pts=strip(box,64,11,.022)
        self.tem=normalized(extract(grey(im),self.pts))
        self.delta=self.pts-np.float32(self.center)
    def seeds(self,im,principal):
        scores=[]
        k=24
        for s in np.exp(np.linspace(math.log(.14),math.log(.985),66)):
            c=principal+s*(self.center-principal)
            mag=self.mag/s
            f=feature(tile(im,c,mag,self.radius+k+9))[9:-9,9:-9].copy()
            cc=similarity_map(f,self.weighted,self.w,self.energy)
            _,high,_,xy=cv.minMaxLoc(cc)
            center2=c+(np.array(xy)-k)/mag
            scores.append((high,np.r_[s,center2]))
        top=[]
        for val,q in sorted(scores,key=lambda r:-r[0]):
            if any(abs(math.log(q[0]/a[0]))<.065 and np.linalg.norm(q[1:]-a[1:])<.075*self.side*q[0] for _,a in top):continue
            top.append((val,q))
            if len(top)==5:break
        return top
    def refine(self,im,seeds):
        q=np.array([r[1] for r in seeds])
        n=len(q);ix=np.arange(n)
        offsets=np.indices((3,3,3)).reshape(3,-1).T-1
        offsets=np.vstack((np.zeros((1,3)),offsets[np.any(offsets!=0,1)]))
        for step in [.020,.013,.008,.005,.003,.0016,.0009,.0005]:
            # Control pixel resolution of the line search at both image scales
            d=np.maximum(.08,step*q[:,0]*self.side*.72)
            delta=offsets[None]*np.stack((step*q[:,0],d,d),axis=1)[:,None,:]
            probes=q[:,None,:]+delta
            trial=probes.astype('f').reshape(-1,3)
            coords=trial[:,None,None,None,1:]+self.delta[None]*trial[:,None,None,None,0,None]
            val,cm=score_signals(im,coords,self.tem)
            scores=val.reshape(n,-1)
            best=scores.argmax(axis=1)
            q=probes[ix,best]
        selected=cm.reshape(n,len(offsets),-1)[ix,best]
        return q,scores[ix,best],selected

def match(image1,image2,box,pp,f,dz=5.):
    m=Model(image1,box);seeds=m.seeds(image2,pp)
    p,votes,segments=m.refine(grey(image2),seeds)
    coarse=np.array([r[0] for r in seeds])
    mixed=.60*votes+.40*coarse
    j=mixed.argmax()
    k=p[j,0];c=p[j,1:]
    different=(np.abs(p[:,0]-k)>.035)|(np.linalg.norm(p[:,1:]-c,axis=1)>.06*k*m.side)
    alternative=np.max(mixed[different],initial=0.)
    support=float(mixed[j]);gap=float(support-alternative)
    T=c-(pp+k*(m.center-pp))
    H=float(dz*k/max(1.e-6,1.-k))
    xy=(m.center-pp)*H/f
    self_shift=-T*dz/(f*max(1.e-6,1.-k))
    return dict(ratio=k,score=support,gap=gap,est_move=self_shift.tolist(),hat_h=H,ex=xy[0],ey=xy[1],
            coarse=coarse[j],fine=votes[j],fraction=float(np.mean(segments[j]>.20)),relative_shift=float(np.linalg.norm(T)/(k*m.side)))
