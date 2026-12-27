"""Track a selected crown with robust per-side texture, keeping images from two epochs separate."""
import numpy as np
import cv2 as cv
from vision5 import strip,normalized,extract,grey,center
from math import ceil

def score_signals(im,points,ref):
    blocks=normalized(extract(im,points))
    cc=np.sum(blocks*ref,axis=2)
    r=np.sort(cc,axis=1)
    return .70*np.mean(r[:,2:-1],1)+.30*np.mean(r,1),cc

class Reference:
    def __init__(self,im,box,band=.02):
        self.pts=strip(box,80,13,band)
        self.template=normalized(extract(im,self.pts))
        self.b=box
    def locate(self,frame,direction,expected,span):
        # Search for displacement from this reference using only known virtual camera translation direction.
        # Translation scale is unknown. Both matched observations and the runner-up are retained.
        start=max(0.,expected-span)
        stop=expected+span
        coarse=np.linspace(start,stop,min(330,max(64,int(ceil((stop-start)/1.3)))))
        vec=direction.astype('f')
        def search(dists):
            xy=self.pts[None]-dists[:,None,None,None,None].astype('f')*vec
            return score_signals(frame,xy,self.template)
        score,c=search(coarse)
        loc=coarse[int(score.argmax())]
        fine=np.linspace(loc-2.4,loc+2.4,49)
        sc,cm=search(fine);j=int(sc.argmax())
        amount=fine[j]
        x=score[np.abs(coarse-amount)>max(6.,self.b['side']*.046)]
        gap=float(sc[j]-(x.max() if len(x) else 0))
        votes=np.mean(np.abs(coarse[c.argmax(0)]-amount)<max(6.,.05*self.b['side']))
        return center(self.b)-amount*direction,dict(best=float(sc[j]),margin=gap,vote=float(votes),amount=float(amount),boundary=amount>=stop-.6 or amount<=start+.6)

def visible_match(v):
    return not v['boundary'] and v['best']>.18 and v['margin']>.02 and v['vote']>=.16

def strength(v):return v['best']+.35*min(.20,v['margin'])+.04*v['vote']
