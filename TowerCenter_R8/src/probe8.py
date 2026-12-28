"""Input-only front end. All proposals are measured before anyone is asked to select.
The identity of a simulation, target type, camera-to-target range and actual drift
are absent by design. The two detector arrays can be cached or computed on the spot.
"""
from pathlib import Path
import math,sys,time
import numpy as np
import cv2 as cv
HERE=Path(__file__).resolve().parent
for d in [HERE/'baseline',HERE/'baseline/contrast']:
    if str(d) not in sys.path:sys.path.insert(0,str(d))
from api7 import candidates,estimate
from design_b import build
from shape7 import center,shape,polygon
from support7 import strongest

def picture_check(im):
    if im.dtype!=np.uint8 or im.shape!=(1080,1920,3):
        raise ValueError('1920 x 1080 BGR uint8 views required')
def evidence(x):
    first,stats,menu=strongest(x)
    if first is None:return dict(group=[],ok=False,confidence=0.)
    return dict(group=menu,ok=stats['accepted4'],confidence=stats['support4'],fields=stats)
def measure_card(first,upper,b,pp,f,rise):
    result=estimate(first,upper,b,pp,f,rise)
    return dict(box=b,result=result)
def observations(first,upper,pp,f,rise,det=None,menu=None):
    picture_check(first);picture_check(upper)
    if len(pp)!=2 or not np.isfinite([*pp,f,rise]).all() or min(f,rise)<=0 or not (0<=pp[0]<1920 and 0<=pp[1]<1080):
        raise ValueError('Valid intrinsics and a positive relative rise are required')
    pp=np.asarray(pp,dtype=float)
    a,b=det if det is not None else (candidates(first),candidates(upper))
    if menu is None:menu=build(first,a,upper,b,rise)['paired']
    assert len(menu)<=5
    info=[evidence(q) for q in (a,b)]
    cards=[measure_card(first,upper,b0,pp,f,rise)for b0 in menu]
    return dict(frames=info,cards=cards)
def position(card):
    p=card['result']
    return np.array([p['ex'],p['ey']],float)
def anchor(card,frame):
    """Express an actually observed polygon or its paired projection in one image."""
    b=card['box'];q=card['result']
    if bool(frame)==bool(b['source']):return b
    focus=np.array([q['fx0'],q['fy0']]);k=q['ratio']
    if not frame and 'lift_u' in q:
        return dict(b,u=q['lift_u'],v=q['lift_v'],side=q['lift_s'])
    if not frame:k=1./k
    u,v=focus+k*(center(b)-focus)
    return dict(b,u=u,v=v,side=b['side']*k)
