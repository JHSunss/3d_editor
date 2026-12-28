"""Compare static observations after an approximately half-turn change in yaw.
Relative heading geometry supplies a conditional axis, not an absolute plumb reading.
"""
from twist8 import initial_pair,corrections,warp_raw,degrees,HALF,I
from turn7 import rotation
from align7 import align
import numpy as np
def opposite(first,second,pp,f):
    seq=initial_pair(first,second,pp,f,True,3)
    valid=[x for x in seq if x['support']>=50 and x['residual']<=.55 and degrees(HALF@x['rotation'])<=5.50]
    if len(valid)<2:return None,dict(reason='turn_unavailable')
    gap=np.array([[degrees(x['rotation']@y['rotation'].T)for y in valid]for x in valid])
    # Choose the geodesic medoid, breaking ties in favour of the refined estimate.
    k=len(valid)-1-int(np.argmin(gap.sum(axis=1)[::-1]))
    winner=valid[k];dis=float(np.sort(gap[k])[1])
    if dis>.12:return None,dict(reason='rotation_disagrees',difference=dis)
    measured=winner['rotation'];one,two=corrections(measured)
    info=dict(reason='opposed',estimated_deg=degrees(one),angle=degrees(measured),difference=dis,
          num=winner['support'],residual=winner['residual'],correction1=one,correction2=two)
    if degrees(one)>2.70:return None,dict(reason='turn_out_of_scope',estimated_deg=degrees(one))
    return warp_raw(first,second,one,two,pp,f),info
def parallel(first,second,pp,f,datum=None):
    trial,info=align(first,second,pp,f)
    if trial is None:return None,dict(reason=info['reason'])
    r=info['rotation']
    adj=I if datum is None else np.asarray(datum,dtype=float).T
    pair=(first,trial)if datum is None else warp_raw(first,second,adj,adj@r.T,pp,f)
    return pair,dict(reason=info['reason'],num=info['features'],residual=info['residual'],
                   correction1=adj,correction2=adj@r.T,estimated_deg=degrees(adj))
