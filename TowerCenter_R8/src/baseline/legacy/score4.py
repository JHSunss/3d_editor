"""R4 pure geometry/evidence rules. This module has no dataset readers.
No input besides the original 60-column per-polygon feature table and image dimensions.
"""
import numpy as np
from detector import strengths
from peers import group_extra

def cap(x):
    return np.clip(x,0.,1.)
def size(a):
    return np.maximum(1.,a[...,5]+a[...,54]*np.where(a[...,6]==3.,np.float32(3.464101615),np.float32(2.)))
def centers(a):return a[...,1:3]+a[...,52:54]
def features4(a):
    # The extra columns are statistics of the very same candidate list, not a second detector.
    return np.concatenate((a,group_extra(a)),axis=-1)
def legacy(a,w,h):
    i=np.arange(len(a))
    r=np.stack([strengths(k[:,:60],w,h) for k in a])
    r=np.where(a[:,:,0]>0,r,0.)
    loc=centers(a)
    top=np.argmax(r,axis=1)
    old=r[i,top]
    far=np.linalg.norm(loc-loc[i,top,None],axis=2)>(.60*a[i,top,5])[:,None]
    alt=np.max(np.where(far,r,0.),axis=1)
    score=old*(.80+.20*cap((old-alt)/.20))
    xy=loc[i,top]
    score=np.where((xy[:,0]>=0)&(xy[:,0]<w)&(xy[:,1]>=0)&(xy[:,1]<h),score,0.)
    return r,top,score

def initial(a,raw,w,h):
    # R3 column definitions are in evidence.FIELDS, beam.BFIELDS. Lengths are in px.
    p=a.transpose(2,0,1)
    side=size(a);order=p[6]
    edge=.54*p[12]+.17*p[13]+.20*p[16]+.09*p[8]
    density=cap((p[23]+.38*p[29])/72)
    inside=cap((p[18]+.40*p[30])/12)
    directions=cap(p[24]/np.where(order==3,3.5,6.5))*.62+.38*cap(p[26]/2.1)
    diversity=cap(p[19]+.8*p[20])*.60+.40*cap(p[20]/.57)
    lattice=.22*density+.22*inside+.13*diversity+.27*directions+.16*cap(p[28]/14)
    # Balance the sides' mean chromaticity, with far less emphasis on perfectly flat lighting.
    like=1/(1+(p[50]/7)**2+(p[51]/4)**2+.35*(p[49]/30)**2)
    strip=.28*p[43]+.17*p[47]+.30*p[37]+.25*p[39]
    support=.40*cap(strip/.57)+.28*cap(p[59]/.50)+.32*like
    distance=np.hypot(p[1]-w*.5,p[2]-h*.5)
    resolution=h/1080.
    position=1/(1+(distance/(1050*resolution))**2+.13*np.maximum(distance/np.maximum(side,75*resolution)-2,0)**2)
    concentration=cap((p[23]+.40*p[29])/(.1+p[33])/1.55)
    rating=.29*edge+.37*lattice+.23*support+.11*concentration
    rating*=(.84+.16*position)*(.74+.26*cap(side/(177*resolution)))
    rating*=(.53+.47*cap(inside/.50))*(.76+.24*cap(diversity/.84))*(.86+.14*cap(edge/.58))
    return .89*rating+.11*raw

def tri_edges(a,score,top,w,h):
    i=np.arange(len(a))
    q=a[i,top];xy=centers(q);s=size(q)
    # Minimum signed clearance of a polygon vertex from the observed image.
    ang=np.arctan2(q[:,4],q[:,3])[:,None]+np.radians([-150.,-30.,90.])
    corners=xy[:,None,:]+s[:,None,None]/np.sqrt(3.)*np.stack((np.cos(ang),np.sin(ang)),axis=2)
    clearance=np.min(np.minimum(corners,[w,h]-corners),axis=(1,2))/s
    dist=np.linalg.norm(centers(a)-xy[:,None,:],axis=2)
    alt=np.where(dist>.26*s[:,None],score,0.).max(axis=1)
    return score[i,top]-alt,clearance

def refinement(a,tri,first,style='outer'):
    """Local reranking. Never create or average coordinates; return an R3 row index."""
    i=np.arange(len(a))
    if style=='none':return first
    p=a.transpose(2,0,1);s=size(a);xy=centers(a)
    angle=np.arctan2(p[4],p[3])
    same_angle=np.cos(3*(angle-angle[i,first,None]))>.94
    dist=np.linalg.norm(xy-xy[i,first,None,:],axis=2)/s[i,first,None]
    ratio=s/s[i,first,None]
    allow=(same_angle&(dist<.32)&(ratio>.78)&(ratio<1.8)&(p[6]==3)&(tri>tri[i,first,None]-.10))
    # Favour an enclosing frame only when it is already credible.
    bigger=cap(np.log(np.maximum(ratio,1.))/np.log(1.5))
    if style=='large':val=tri+.04*bigger
    else:
        val=tri+.04*bigger+.04*cap(1.-p[49]/30.)+.035*cap(1.-p[50]/5.)
        val+=.020*cap((p[13]-.30)/.42)+.015*cap(p[64]/.72)
    return np.where(allow,val,-100.).argmax(1)

def rank(a,w=1920,h=1080,vote=True):
    """One entry per frame for each decision path. No threshold lookup here."""
    assert a.ndim==3 and a.shape[2]==73
    i=np.arange(len(a));p=a.transpose(2,0,1)
    raw,j,base=legacy(a,w,h)
    s=size(a);pts=centers(a);n=p[6]
    old=a[i,j];orig_tri=initial(a,raw,w,h)
    peer=.40*cap(p[63]/1.25)+.27*cap(p[64]/.59)+.22*cap(p[62]/3.80)+.11*cap(p[70]/.58)
    t=orig_tri-.025*(1-cap(p[26]/1.65))-.075*cap((p[50]+2*p[51]-4)/12.)
    if vote:t-=.092*(1-peer)
    t=np.where((n==3)&(p[0]>0),t,-1.)
    j3=t.argmax(1)
    row3=a[i,j3]
    gap3,edge=tri_edges(a,t,j3,w,h)
    # Squares need crossing linework. Parallel roof ridges alone are not sufficient.
    angular=cap((p[19]+p[20]-.30)/.60)
    brace=.40*cap(p[28]/9)+.36*angular+.24*cap(p[26]/3)
    color=cap(p[30]/4.)
    spread=cap((p[49]-27)/15)*(1.-.80*angular)
    confirm=.45*brace+.20*color+.20*cap(p[37]/.6)+.15*(peer if vote else 1.)
    quad=np.where((n==4)&(p[0]>0),raw*.75+.25*confirm-.15*spread,-1.)
    j4=quad.argmax(1)
    far=np.linalg.norm(pts-pts[i,j4,None],axis=2)>.45*s[i,j4,None]
    qlead=quad[i,j4]
    qgap=qlead-np.max(np.where(far,quad,0.),axis=1)
    qual4=qlead-.55*np.maximum(0,.13-qgap)-.11*(1.-brace[i,j4])-.10*(1.-color[i,j4])
    lead=t[i,j3]
    qual3=lead-.75*np.maximum(0,.11-gap3)-.09*cap((.10-edge)/.20)-.05*cap((.60-row3[:,12])/.12)
    def in_frame(k):
        xy=pts[i,k]
        return (xy[:,0]>=0)&(xy[:,0]<w)&(xy[:,1]>=0)&(xy[:,1]<h)
    outer=refinement(a,t,j3)
    large=refinement(a,t,j3,'large')
    return dict(old=j,qold=base,jn=j3,jq=j4,outer=outer,large=large,rank3=lead,tri=qual3,quad=qual4,rank4=qlead,
        margin=gap3,clear=edge,gap4=qgap,n=old[:,6],r3=old,a3=row3,a4=a[i,j4],oc=pts[i,j],tc=pts[i,j3],fc=pts[i,j4],
        s=s[i,j],s3=s[i,j3],s4=s[i,j4],oi=np.linalg.norm(pts[i,j3]-pts[i,j],axis=1)/s[i,j3],
        valid3=(lead>0)&in_frame(j3),valid4=(qlead>0)&in_frame(j4),valid_outer=in_frame(outer),valid_large=in_frame(large))
