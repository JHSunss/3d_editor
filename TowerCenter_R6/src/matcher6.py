"""R6 two-height tower registration. Pure image functions and a mandatory rejection state.
Only the two static color observations, one polygon, intrinsics and relative rise are inputs.
No device, filesystem or GIS access in this module.
"""
import math
import cv2 as cv
import numpy as np
from profiles6 import Profile
from optics6 import calibrate

def combine(bank):
    # Partial occlusions can replace some backgrounds seen through the lattice.
    # Score bounded absolute errors, oriented normal derivatives, a clipped
    # contrast channel and corner support, without changing the original click.
    return .55*bank[4]+.25*bank[2]+.10*bank[3]+.10*bank[8]

def measure(profile):
    k=profile.steps
    bank,patch,votes=profile.compute(k,True)
    scores=combine(bank)
    # Keep distinct modes: a narrow grid sometimes under-samples a good competitor.
    sel=[]
    for j in np.argsort(-scores,kind='stable'):
        if all(abs(k[j]-m)>.012 for m in sel):sel.append(k[j])
        if len(sel)==4:break
    dk=float(k[1]-k[0])
    zoom=np.unique(np.clip(np.asarray(sel)[:,None]+np.arange(-10,11)*dk/10.,.106,.993))
    b,p,w=profile.compute(zoom,True)
    return np.r_[k,zoom].astype(float),np.c_[bank,b],np.r_[patch,p],np.r_[votes,w]

def stats(measured,p1,pp,f,dz,focus,box,unc):
    k,bank,patch,edgevotes=measured
    scores=combine(bank)
    j=int(np.argmax(scores))
    h=dz*k/(1.-k)
    scale=k[j];z=h[j]
    d=(p1-pp)/f
    distance=h*np.linalg.norm(d)
    sep=np.abs(distance-distance[j])
    # Treat peaks close in metres as equivalent, even when their raw scales differ.
    mask=sep>.30
    alt=np.max(scores[mask],initial=0.)
    ids=np.array([0,2,3,4,6,8])
    cues=sep[bank[ids].argmax(1)]
    subset=sep[edgevotes.argmax(0)]
    support=(patch[j]>.16)
    side_support=support.reshape(box['n'],4).sum(1)
    pixel_radius=box['side']/(2*math.sin(math.pi/box['n']))
    lever=math.hypot(np.linalg.norm(p1-focus),pixel_radius)
    transverse=distance[j]*unc/max(1.e-6,scale*lever)
    info=dict(ratio=float(scale),hat_h=float(z),ex=float(d[0]*z),ey=float(d[1]*z),radius=float(distance[j]),
        move_x=float((pp-focus)[0]*dz/f),move_y=float((pp-focus)[1]*dz/f),
        score=float(scores[j]),runner=float(alt),gap=float(scores[j]-alt),
        appearance=float(bank[4,j]),gradient=float(bank[2,j]),corner=float(bank[8,j]),regular=float(bank[0,j]),
        vote=float(support.mean()),sides=int(np.sum(side_support>=2)),agree=int(sum(cues<.22)),
        kept=int(sum(subset<.22)),spread_side=float(np.median(subset)),spread_cue=float(np.median(cues)),
        uncertainty=float(transverse),n=box['n'])
    return info

def decide(q):
    if not q or 'ratio' not in q:return 'no_motion'
    if q['ngood']<50 or q['frac']<.28 or q['spread']<.08 or q['unc']>3.:return 'flow'
    if q['tone_mad']>15.:return 'exposure'
    if not .115<q['ratio']<.965 or q['uncertainty']>.075:return 'geometry'
    if q['score']<.32 or q['vote']<.33 or q['sides']<2:return 'evidence'
    if q['gap']<.030:return 'rival'
    if q['agree']<3 or q['kept']<q['n']-1:return 'stability'
    return 'accepted'

def fit6(g1,g2,box,pp,f,dz,details=False):
    obs,y=calibrate(g1,g2,pp)
    if obs is None:return dict(accepted=False,reason='no_motion')
    e=np.array([obs['fx0'],obs['fy0']])
    p1=np.array([box['u'],box['v']])
    profile=Profile(g1,y,box,e)
    result=measure(profile)
    info=stats(result,p1,pp,f,dz,e,box,obs['unc'])
    q=dict(**obs,**info)
    q['reason']=decide(q);q['accepted']=q['reason']=='accepted'
    if details:q['_profile']=result
    return q
def locate6(first,second,box,principal,f,relative_z,details=False):
    if first.shape!=second.shape or relative_z<=0 or f<=0:raise ValueError('Invalid input')
    p=np.asarray(principal,float)
    return fit6(cv.cvtColor(first,cv.COLOR_BGR2GRAY),cv.cvtColor(second,cv.COLOR_BGR2GRAY),box,p,float(f),float(relative_z),details)
