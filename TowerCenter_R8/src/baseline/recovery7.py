"""R7 second-stage recovery from a clipped first frame with a valid upper selection."""
from shape7 import shape
from partial7 import visibility,overlap_rule
from witness7 import measure
import numpy as np

def qualify(q):
    return (q['features']>=4 and q['span']>=.30 and q['feature_sides']>=2
            and q['scatter'] is not None and q['scatter']<=.075)
def clipped_context(box,raw):
    if not box.get('source') or not raw.get('inverse_k') or not raw.get('ratio'):return False
    if raw['reason'] not in ['evidence','coverage','edges','inverse_support']:return False
    low=dict(u=raw['lift_u'],v=raw['lift_v'],side=raw['lift_s'],theta=box['theta'],n=box['n'])
    f,n=visibility(low)
    if n==box['n'] or f.mean()>=.94 or f.mean()<.22:return False
    if raw['unc']>1.8 or raw['ngood']<100 or raw['frac']<.40 or raw['tone_mad']>10.:return False
    if raw['gap']<.025 or raw['loop_m']>.10 or raw['inverse_segments']<4:return False
    return bool(.115<raw['inverse_k']<.965 and raw['inverse_score']>=.285 and raw['inverse_gap']>=.055)
def rule(box,raw,dz,support):
    out=overlap_rule(box,raw,dz)
    if out['accepted'] or not clipped_context(box,raw):return out
    if support and qualify(support):
        k=raw['inverse_k']
        out.update(accepted=True,reason='corners',ex=raw['inverse_x'],ey=raw['inverse_y'],ratio=k,hat_h=dz*k/(1.-k))
    return out
def audit_partial(low,high,b,pp,f,dz,pred,all_points=False):
    if b['source']==0:return {}
    if not all_points and not clipped_context(b,pred):return {}
    return measure(low,high,b,pp,f,dz,pred)
