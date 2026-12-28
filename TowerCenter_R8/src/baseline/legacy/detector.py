"""Blind single-image detector for regular three- or four-leg lattice crowns.
The only observation is a BGR image. No per-site data, height, pose, frames, priors on
fixture locations, annotated strokes, or learned parameters are loaded.
"""
import numpy as np
import cv2 as cv
from lines import segments
from evidence import features
from beam import beam_features

def strengths(a,w,h,mono=False):
    # Manual, saturating dimensions. Values here are ranking scores, not probabilities.
    x=a.T
    n=x[6];side=x[5]
    def cap(z):return np.clip(z,0.,1.)
    edge=.58*x[12]+.17*x[13]+.10*x[8]+.15*x[16]
    density=cap((x[23]+.30*x[29])/(27+.035*side))
    inside=cap((x[18]+.55*x[30])/7)
    diversity=cap((x[19]+x[20])/.94)
    repeated=.60*cap(x[24]/np.where(n==3,4.3,6.))+.40*cap(x[26]/2.6)
    cross=cap(x[28]/10)
    scale=cap(side/(58*h/1080))
    lattice=.21*density+.14*inside+.12*diversity+.35*repeated+.18*cross
    distance=np.hypot(x[1]-w/2,x[2]-h/2)
    centrality=1./(1.+.15*(distance/(.519*h))**2+.07*np.maximum(distance/np.maximum(side,.074*h)-2.6,0.)**2)
    col=1. if mono else (.84+.16*cap(x[29]/16))
    beam=.25*x[39]+.20*x[48]+.17*x[46]+.18*x[47]+.20*x[43]
    verify=.40+.60*cap((beam-.17)/.28)
    material=1. if mono else (.68+.32*cap(np.hypot(x[41],x[42])/16))
    fill=.74+.26*cap((x[18]+.55*x[30])/5)
    consistency=.94+.06/(1.+x[49]/10)
    return (.19+edge)*(.25+.75*lattice)*(.88+.12*scale)*(.68+.32*centrality)*col*verify*material*fill*consistency

def choose(a,w,h,mono=False):
    if len(a)==0:
        return dict(u=None,v=None,side=0.,order=0,angle=0.,raw=0.,alt=0.,quality=0.,base_u=None,base_v=None,base_n=0)
    value=strengths(a,w,h,mono)
    j=np.argmax(value)
    p=a[j]
    centers=a[:,1:3]+a[:,52:54]
    u,v=centers[j]
    outside=np.hypot(centers[:,0]-u,centers[:,1]-v)>.60*p[5]
    alt=float(np.max(value[outside],initial=0.))
    raw=float(value[j])
    # Penalize a second strong polygon in a spatially different region.
    quality=raw*(.8+.2*min(1.,max(0.,(raw-alt)/.20)))
    if not (0<=u<w and 0<=v<h):quality=0.
    # Geometry-only ablation: select the best average / weakest edge support.
    base=a[np.argmax(.65*a[:,12]+.35*a[:,13])]
    return dict(u=float(u),v=float(v),side=float(p[5]+p[54]*(3.464101615 if int(p[6])==3 else 2.)),
        order=int(p[6]),angle=float(np.degrees(np.arctan2(p[4],p[3]))),raw=raw,alt=alt,quality=quality,
        base_u=float(base[1]),base_v=float(base[2]),base_n=int(base[6]))

def identify(bgr,mono=False):
    if mono:
        bgr=cv.cvtColor(cv.cvtColor(bgr,cv.COLOR_BGR2GRAY),cv.COLOR_GRAY2BGR)
    h,w=bgr.shape[:2]
    line=segments(bgr,gray_only=mono)
    prop=features(line,w,h)
    evidence=beam_features(bgr,prop)
    return choose(np.column_stack([prop,evidence]),w,h,mono)
