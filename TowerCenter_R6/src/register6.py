"""Offline R6 entrypoint. The registration kernel accepts no scene metadata."""
import numpy as np
import cv2 as cv
from matcher6 import Profile,measure,stats
from gate6 import review
from exposure6 import calibrate_pair

def locate(first,second,box,principal,f,dz,details=False):
    if first.shape!=second.shape or dz<=0. or f<=0.:raise ValueError('Invalid image or calibration')
    pp=np.asarray(principal,float)
    g=cv.cvtColor(first,cv.COLOR_BGR2GRAY)
    z=cv.cvtColor(second,cv.COLOR_BGR2GRAY)
    obs,y=calibrate_pair(g,z,pp)
    if obs is None:return dict(accepted=False,reason='no_motion')
    e=np.array([obs['fx0'],obs['fy0']])
    p1=np.array([box['u'],box['v']])
    profile=Profile(g,y,box,e)
    measured=measure(profile)
    out=review(dict(**obs,**stats(measured,p1,pp,float(f),float(dz),e,box,obs['unc'])))
    if details:out['_profile']=measured
    return out
