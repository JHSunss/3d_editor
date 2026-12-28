"""Rotation-only tools; no data reader, navigation, GPS or tower priors.
A half-turn can identify a fixed camera boresight bias only if the physical
axis of the change in heading is vertical. It does not measure gravity.
"""
import numpy as np
import cv2 as cv
import math
from probe8 import picture_check
from turn7 import spin,rotation,rotvec,estimates
HALF=np.diag([-1.,-1.,1.])
I=np.eye(3)
def degrees(r):
    return float(np.degrees(np.arccos(np.clip((np.trace(r)-1)*.5,-1.,1.))))
def point_up(relative):
    """Minimal rotation from the positive-z eigenaxis of the actual camera turn to e_z."""
    val,vec=np.linalg.eigh((relative+relative.T)*.5)
    n=vec[:,-1].copy()
    if n[2]<0:n=-n
    t=np.array([n[1],-n[0],0.])
    s=np.linalg.norm(t);angle=math.atan2(s,n[2])
    if s<1.e-12:return I
    return cv.Rodrigues(t*(angle/s))[0]
def corrections(relative):
    q1=point_up(relative)
    return q1,q1@relative.T
def initial_pair(first,second,pp,f,half=True,repeats=1):
    picture_check(first);picture_check(second)
    p=HALF if half else I
    out=[]
    for i in range(repeats):
        other=second if i==0 and not half else spin(second,pp,f,p)
        info=estimates(first,other,pp,f)
        if info is None:break
        p=info['joint'].T@p
        m=p.T
        out.append(dict(rotation=m,support=info['joint_support'],residual=info['joint_residual'],
            amount=degrees(info['joint']),features=info['all_points'],plane=info['plane_points'],
            axis=degrees(point_up(m)) if half else None))
    return out
def warp_raw(first,upper,q1,q2,pp,f):
    apply=lambda x,r:spin(x,pp,f,r)if degrees(r)>.00001 else x
    return apply(first,q1),apply(upper,q2)
