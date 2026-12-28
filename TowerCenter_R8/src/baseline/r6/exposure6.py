"""Match raw frames first. Recover a global exposure change from corresponding patches only.
Guard against mistaking a change in field of view for an exposure change.
"""
import cv2 as cv
import numpy as np
from motion6 import fit
from optics6 import tone,sample_grey

def decorrelate(g):
    # Suppress slowly varying intensity before a backup optical-flow search.
    bg=cv.GaussianBlur(g,(0,0),3.3)
    return cv.addWeighted(g,1.55,bg,-1.55,128.)

def rate(sol):
    if sol is None:return 0.
    q=sol[0]
    return q['ngood']*(.25+q['frac'])*min(1.,q['spread']/.3)/(1.+q['unc'])

def values(g1,g2,solution):
    q,p,t,w,mask,ratios=solution
    x=sample_grey(g2,t[mask]);y=sample_grey(g1,p[mask])
    ww=w[mask]*((x>=7)&(x<=246)&(y>=7)&(y<=246))
    return x,y,ww

def response(data):
    x,y,ww=data
    if ww.sum()<12:return 1.,0.,float(np.median(abs(x-y)))
    # Center the data for conditioning and reject clipped points and outliers.
    z=np.stack([x-128,np.ones_like(x)],axis=1)
    yy=y-128.
    affine=np.array([1.,0.])
    prior=np.diag([1000.,.015])
    for width in [55.,18.,9.,5.,3.,2.]:
        noise=(yy-z@affine)/width
        wt=ww/(1.+noise**2)
        affine=np.linalg.solve((z.T*wt)@z+prior,(z.T*wt)@yy+prior[:,0])
    gain=float(affine[0]);bias=float(affine[1]+128.*(1.-gain))
    return gain,bias,float(np.median(abs(y-gain*x-bias)))

def calibrate_pair(g1,g2,principal):
    sol=fit(g1,g2,principal,True)
    data=None
    if sol is not None:
        data=values(g1,g2,sol)
        raw=float(np.median(abs(data[1]-data[0])))
    method='raw'
    if sol is None or sol[0]['ngood']<105 or sol[0]['frac']<.45 or raw>5.:
        alt=fit(decorrelate(g1),decorrelate(g2),principal,True)
        if rate(alt)>rate(sol):
            sol=alt;method='contrast';data=values(g1,g2,sol)
    if sol is None:return None,g2
    a,b,residual=response(data)
    if not .4<=a<=2.4:return None,g2
    # The final grey-scale channel uses the original exposure if the predicted
    # difference at corresponding features is smaller than the sensor noise.
    magnitude=float(np.median(abs((a-1)*data[0]+b)))
    if magnitude>75.:return None,g2
    out=g2
    if magnitude>1.7:
        out=tone(g2,a,b)
        refined=fit(g1,out,principal,True)
        if rate(refined)>=.80*rate(sol):
            sol=refined;method='corrected'
            u,v,m=response(values(g1,g2,sol))
            if .4<=u<=2.4 and m<=residual*1.2+.5:
                a,b,residual=u,v,m
                out=tone(g2,a,b)
    result=dict(**sol[0],gain=a,bias=b,tone_mad=residual,flow_mode=method,correction=magnitude)
    return result,out
