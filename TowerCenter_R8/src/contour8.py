"""Cross-view measurement along the n boundary members, based on sampled pixels only.
At every position along a side, check whether a colour/luminance step is mainly
normal to the side. A crossing bar alone should not provide the whole response.
"""
from probe8 import anchor
from shape7 import center,normals,apothem
import cv2 as cv
import numpy as np
def profile8(im,poly):
    # Same normal offsets on both crops. Each side is split into 6 spans of 8 samples.
    n=poly['n'];s=poly['side']
    t=np.linspace(-.415,.415,48)
    ofs=np.linspace(-.112,.112,41)
    normal=normals(poly)
    tangent=np.c_[-normal[:,1],normal[:,0]]
    du=max(1.16,min(3.2,s*.013))/s
    choices=[]
    local=apothem(n)+ofs
    for axis,along in [(1,0),(-1,0),(0,1),(0,-1)]:
        choices.append(center(poly)+s*((local+axis*du)[None,:,None,None]*normal[:,None,None,:]+
                               (t+along*du)[None,None,:,None]*tangent[:,None,None,:]))
    xy=np.stack(choices).astype('f')
    ok=np.all((xy>=[0,0])&(xy<[im.shape[1]-1,im.shape[0]-1]),axis=(0,4))
    z=cv.remap(im,xy.reshape(-1,48,2),None,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101).reshape(4,n,-1,48,3).astype('f')
    def signals(diff):
        y=.24*(diff[...,0]+diff[...,2])+.52*diff[...,1]
        chrom=.72*(diff[...,2]-diff[...,0])
        return y,chrom,np.sqrt(y*y+chrom*chrom)
    y,c,mag=signals(z[0]-z[1]);across=signals(z[2]-z[3])[2]
    strength=mag/(mag+.72*across+12.)
    basic=(strength*ok).reshape(n,-1,6,8).mean(3)
    align=ok/(mag+.72*across+12.)
    signed=np.hypot((align*y).mean(2),(align*c).mean(2))
    peak=.45*basic.mean(2)+.32*signed+.23*np.sort(basic,axis=2)[:,:,1]
    continuity=(basic>.32).mean(2)
    return peak,continuity,ok.mean(2)
def contour(first,upper,card):
    a=profile8(first,anchor(card,0));b=profile8(upper,anchor(card,1))
    w0,w1=a[2],b[2]
    z=(a[0]*w0+b[0]*w1)/np.maximum(.5,w0+w1)
    peak=.72*z+.28*np.minimum(a[0],b[0])
    quality=peak.max(1);weak=float(quality.min());mean=float(quality.mean())
    cov=(a[1]+b[1]).max(1)*.5
    strength=max(float(w0.mean()),float(w1.mean()))
    return dict(weak=weak,mean=mean,continuity=float(cov.mean()),coverage=strength,
                both=float(np.minimum(a[0],b[0]).max(1).min()),best=float(np.maximum(a[0],b[0]).max(1).min()),
                boundary=.6*weak+.4*mean)
