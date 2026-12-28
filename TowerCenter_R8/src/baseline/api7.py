"""Small offline API: form a menu from pixels, then localize the operator's single choice.
No site, true tower height, physical beam dimensions, GNSS or commanded XY are required.
"""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
for q in (HERE,HERE/'legacy',HERE/'r6'):
    if str(q) not in sys.path:sys.path.insert(0,str(q))
import numpy as np
import cv2 as cv
from detector import segments,features,beam_features
from peers import support
from families7 import options
from design_b import build,screen,from_first
from shape7 import shape
from final6 import locate as solve6
from transfer7 import reverse
from recovery7 import audit_partial

def candidates(im):
    if im.dtype!=np.uint8 or im.shape!=(1080,1920,3):
        raise ValueError('Expected a calibrated 1920 x 1080 BGR uint8 image')
    lines=segments(im)
    raw=features(lines,1920,1080)
    x=np.column_stack((raw,beam_features(im,raw)))
    if len(x)<360:
        v=np.zeros((360-len(x),x.shape[1]),'f');v[:,5]=1.;v[:,6]=3.
        x=np.vstack([x,v])
    return np.column_stack([x,support(x)])

def menu(first,second=None,rise=2):
    if not np.isfinite(rise) or rise<=0:raise ValueError('Positive rise required')
    x=candidates(first)
    if second is None:
        # This path cannot consult an upper image. It is testable before the second capture.
        return from_first(options(first,x))
    return build(first,x,second,candidates(second),rise)['paired']

def estimate(first,second,selected,principal,focal_px,rise_m):
    """ex,ey are relative to the first camera, right/down in the aligned image axes, in metres.
    Reject a candidate whenever accepted is false. Trial coordinates can exist after rejection.
    """
    if not np.isfinite(rise_m) or not np.isfinite(focal_px) or min(rise_m,focal_px)<=0:
        raise ValueError('Positive camera calibration and relative displacement are required')
    if first.shape!=second.shape or first.shape!=(1080,1920,3):
        raise ValueError('Inputs must be aligned frames of the original resolution')
    source=selected.get('source',0)
    if source not in (0,rise_m):raise ValueError('The selected frame does not belong to this pair')
    b=shape(selected);pp=np.asarray(principal,float)
    if not source:return solve6(first,second,b,pp,focal_px,rise_m)
    b['source']=source
    pred=reverse(first,second,b,pp,focal_px,rise_m)
    check=audit_partial(first,second,b,pp,focal_px,rise_m,pred)
    return dict(screen('paired',b,pred,rise_m,check),**check)
