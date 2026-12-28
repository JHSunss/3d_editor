"""R5 image matcher and the R5 drift-aware accept gate from extension.second."""
from joint5 import match
def accept(q):
    return bool(.11<q['ratio']<.96 and q['relative_shift']<.31 and q['fraction']>=.4 and
             q['score']>=.33 and q['fine']>=.30 and q['gap']>=.035)
def locate5(im1,im2,box,center,f,dz):
    q=match(im1,im2,box,center,f,dz)
    q['accepted']=accept(q)
    return q
