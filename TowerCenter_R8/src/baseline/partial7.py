"""Experimental confidence checks for genuinely partial, common support on the lower image.
The R6 code and decision are retained unchanged. Any auxiliary acceptance has an explicit tag.
"""
import math
import numpy as np
from shape7 import polygon

def visibility(first_box,width=1920,height=1080):
    p=polygon(first_box);u=np.linspace(.012,.988,80)
    points=p[:,None,:]+(np.roll(p,-1,axis=0)-p)[:,None,:]*u[None,:,None]
    common=np.all((points>=1)&(points<np.array([width-2,height-2])),axis=-1)
    visible=np.all((p>=0)&(p<np.array([width,height])),axis=-1)
    return common.mean(1),int(visible.sum())

def overlap_rule(box,q,dz,policy='partial'):
    out=dict(q)
    if box.get('source',0)==0 or q['accepted'] or q['reason'] not in ('evidence','coverage','edges','inverse_support'):
        return out
    if not q.get('inverse_k') or not q.get('ratio'):return out
    n=box['n']
    first=dict(u=q['lift_u'],v=q['lift_v'],side=q['lift_s'],theta=box['theta'],n=n)
    faces,corners=visibility(first)
    d=float(np.mean(faces))
    if d>=.94 or d<.28 or corners==n or (faces>.25).sum()<2:return out
    if q['unc']>1.8 or q['ngood']<100 or q['frac']<.40 or q['tone_mad']>10.:return out
    if q['score']<.18 or q['gap']<.05 or q['loop_m']>.08:return out
    if not .115<q['inverse_k']<.965:return out
    if q['inverse_segments']<4 or q['inverse_score']<.35 or q['inverse_gap']<.08:return out
    if q['inverse_sides']<2 or q['inverse_votes']<max(4,math.ceil(.60*q['inverse_segments'])):return out
    k=q['inverse_k']
    out.update(accepted=True,reason='partial',ex=q['inverse_x'],ey=q['inverse_y'],ratio=k,hat_h=dz*k/(1.-k))
    return out
