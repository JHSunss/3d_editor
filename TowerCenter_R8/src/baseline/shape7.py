"""Single-image shape hypotheses. Coordinates are always in the first observation's image.
No scene, world scale, site, height or pose labels are read here.
"""
import math
import numpy as np
import cv2 as cv

def center(b):return np.array([b['u'],b['v']],float)
def normals(b):
    t=b['theta']-np.pi/2+np.arange(b['n'])*2*np.pi/b['n']
    return np.stack([np.cos(t),np.sin(t)],1)
def polygon(b):
    n=int(b['n'])
    t=b['theta']-np.pi/2-np.pi/n+np.arange(n)*2*np.pi/n
    return center(b)+b['side']/(2*np.sin(np.pi/n))*np.c_[np.cos(t),np.sin(t)]
def apothem(n):return .5/math.tan(math.pi/n)
def shape(b):
    return dict(u=float(b['u']),v=float(b['v']),theta=float(b['theta']),side=float(b['side']),n=int(b['n']))
def create(b,method,c=None,side=None,theta=None,source=0,**info):
    q=shape(b)
    if c is not None:q.update(u=float(c[0]),v=float(c[1]))
    if side is not None:q['side']=float(side)
    if theta is not None:q['theta']=float(theta)
    return dict(**q,method=method,source=source,**info)
def from_offsets(b,offset,method,**info):
    delta=np.asarray(offset,float)
    n=b['n'];r=b['side'];s=r*(1.+delta.mean()/apothem(n))
    c=center(b)+(2.*r/n)*np.sum(normals(b)*delta[:,None],axis=0)
    return create(b,method,c,s,**info)
def eligible_image(b,w,h):
    return bool(np.all(np.isfinite([b['side'],b['u'],b['v'],b['theta']])) and b['side']>=20 and
                0<=b['u']<w and 0<=b['v']<h)
def angle_difference(b,a):
    return math.remainder(b['theta']-a['theta'],2*math.pi/b['n'])
def similar(b,a,position=.055,size=.068,orientation=.058):
    if a['n']!=b['n'] or a.get('source',0)!=b.get('source',0):return False
    return bool(math.dist(center(b),center(a))<position*min(a['side'],b['side']) and abs(math.log(b['side']/a['side']))<size and abs(angle_difference(b,a))<orientation)
def pack(ls,w=1920,h=1080,limit=5):
    m=[]
    for x in ls:
        if x is None or not eligible_image(x,w,h) or any(similar(x,b) for b in m):continue
        m.append(dict(x,rank=len(m)+1))
        if len(m)>=limit:break
    return m
def original(menu):
    return [create(b,'r6',priority=b['rank'],rank=b['rank'])for b in menu]
def first_of(menu,n):return next((b for b in menu if b['n']==n),None)
def center_distance(b,w=1920,h=1080):
    return float(np.linalg.norm((center(b)-np.array([w/2,h/2]))/np.array([w/2,h/2])))
def margin(b,w=1920,h=1080):
    v=polygon(b)
    return float(np.minimum(v,[w,h]-v).min()/b['side'])
def transverse(b,d,w=1920,h=1080):
    v=center(b)-np.array([w/2,h/2])
    return center(b)+b['side']*d*v/max(1.,np.linalg.norm(v))
def profiles(im,b):
    """Parallel, signed, repeated line evidence across all faces of the polygon.
    The normal coordinate is relative to the displayed side length, not to a metric dimension.
    """
    s=b['side'];n=b['n'];ap=apothem(n)
    axis=normals(b);tangent=np.c_[-axis[:,1],axis[:,0]]
    du=np.linspace(-.26,.26,131)
    # A central portion remains in support for a range of possible inradii.
    t=np.linspace(-.375,.375,61)
    pt=center(b)+((ap+du)[None,:,None,None]*axis[:,None,None,:]+t[None,None,:,None]*tangent[:,None,None,:])*s
    h,w=im.shape[:2]
    ok=np.all((pt>=1)&(pt<np.array([w-2,h-2])),axis=-1)
    val=cv.remap(im,pt.astype('f').reshape(-1,len(t),2),None,cv.INTER_LINEAR,
            borderMode=cv.BORDER_REFLECT_101).reshape(n,-1,len(t),3).astype('f')
    gray=(val[:,:,:,0]+val[:,:,:,2])*.24+val[:,:,:,1]*.52
    chrom=(val[:,:,:,2]-val[:,:,:,0])*.72
    def reduce(y,axis=2):
        return np.mean(y,axis)
    def shifted(x,k):
        return np.roll(x,-k,axis=1)
    def response(apart):
        a=shifted(gray,apart);bb=shifted(gray,-apart)
        c=shifted(chrom,apart);d=shifted(chrom,-apart)
        valid=shifted(ok,apart)&shifted(ok,-apart)
        grad=a-bb;colour=c-d
        strength=np.sqrt(grad*grad+colour*colour)
        amp=strength/(strength+13.)*valid
        # Prefer a coherent gradient direction along a member rather than isolated bars crossing it.
        comp=reduce((grad/(strength+13.))*valid)
        tint=reduce((colour/(strength+13.))*valid)
        return .46*reduce(amp)+.54*np.hypot(comp,tint)
    a=response(2);broad=response(4)
    flat=np.abs(gray-np.roll(gray,1,axis=2))+np.abs(chrom-np.roll(chrom,1,axis=2))*.4
    consistency=reduce(ok*10./(10.+flat))
    edge=(a*.62+broad*.38)*(.65+.35*consistency)
    edge[:,:5]=0;edge[:,-5:]=0
    return du,edge,reduce(ok)
def variants(im,b):
    """Ablation catalogue, including a fixed scaling control with *unchanged* center."""
    du,energy,coverage=profiles(im,b)
    n=b['n'];ap=apothem(n)
    out={}
    def add(tag,d,**info):
        if np.ndim(d)==0:d=np.full(n,d)
        out[tag]=from_offsets(b,d,tag,**info)
    # Equal-radius inward hypotheses use the edge response common to several sides.
    good=np.clip(coverage/.85,.02,1.)
    support=(energy*good).sum(0)/np.maximum(.75,good.sum(0))
    drop=np.sort(energy,axis=0)
    common=.5*support+.35*drop[1:].mean(0)+.15*drop[0]
    valid=(du>=-.33*ap)&(du<=-.09*ap)
    j=int(np.argmax(np.where(valid,common,-1.)))
    inward=du[j]
    add('plain80',-.20*ap)
    add('inside',inward,line=float(common[j]))
    d=np.where(valid,common**3,0.)
    mean=float(np.sum(du*d)/max(1.e-6,d.sum()))
    if d.sum()<1.e-5:mean=-.20*ap
    add('moment',mean,line=float(common[j]))
    for target,name,width in [(0.,'near',.050),(inward,'joint',.055),(mean,'infit',.067),(-.20*ap,'inner',.095),(.12*ap,'outer',.090)]:
        # All sides have the same nominal apothem. Allow 1 or 2 of them to come from a
        # different repeated contour before re-solving the regular hull.
        prior=(du-target)/width
        score=energy-.125*prior[None,:]**2
        peaks=np.argmax(score,1)
        r=du[peaks]
        strength=energy[np.arange(n),peaks]
        delta=target+(r-target)*np.clip((strength-.04)/.22,0.,1.)
        add(name,delta,line=float(strength.mean()))
        if name in ('inner','infit','near'):
            # Take the strongest n-1 sides to suppress arbitrary texture on an occluded face.
            reliable=np.argsort(-strength)[:n-1]
            d=delta.copy();d[int(np.argmin(strength))]=np.mean(d[reliable])
            add(name+'-strong',d)
    return out
