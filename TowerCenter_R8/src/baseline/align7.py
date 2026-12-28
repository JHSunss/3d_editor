"""Optional image-only correction of small relative camera rotations.
The first view remains the calibration anchor. Does not estimate a common absolute tilt.
"""
import numpy as np
from turn7 import spin,rotvec,estimates

def align(first,upper,pp,f):
    evidence=estimates(first,upper,pp,f)
    if evidence is None:return None,dict(reason='rotation_unavailable')
    r=evidence['joint'];amount=np.linalg.norm(rotvec(r))
    if evidence['joint_support']<50 or evidence['joint_residual']>.55 or amount>3.:
        return None,dict(reason='rotation_unstable')
    used=(amount>=.065)
    corrected=spin(upper,pp,f,r.T) if used else upper
    return corrected,dict(reason='corrected' if used else 'unchanged',rotation=r if used else np.eye(3),
        features=evidence['joint_support'],residual=evidence['joint_residual'])
