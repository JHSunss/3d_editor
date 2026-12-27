"""Estimate range from two same-orientation views, with known relative camera translation only."""
import numpy as np
from vision5 import center,ratio_search

def locate(first,second,box,principal,f,relative_z,relative_xy=(0.,0.)):
    # If the second station has a known lateral displacement b, the unknown scale s obeys
    # p2 = c + s*(p1-c) - (1-s)*f*b/dz. Eliminate translation by changing the zoom center.
    pivot=np.asarray(principal)-np.asarray(relative_xy)*f/relative_z
    q=ratio_search(first,second,box,pivot,band=.02)
    s=q['ratio']
    accepted=(.11<s<.96 and q['score']>=.23 and q['gap']>=.02 and q['fraction']>=.40 and q['agree']>=.24)
    height=float(relative_z*s/(1.-s))
    predicted=(center(box)-principal)*height/f
    return dict(**q,accepted=bool(accepted),hat_h=height,ex=float(predicted[0]),ey=float(predicted[1]))
