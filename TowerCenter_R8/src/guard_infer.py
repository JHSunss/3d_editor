# Extract of the frozen R4 guard, for standalone use.
import numpy as np
from score4 import size,centers
def veto(x,branch,w=1920,h=1080):
    """Bit flags: distant triangle, single boundary, parallel texture, distant rescue square."""
    n=x[:,6]
    relative=np.linalg.norm(centers(x)-[w*.5,h*.5],axis=1)/size(x)
    far_triangle=(n==3)&(relative>2.5)
    no_second_edge=(n==4)&(x[:,16]<.20)
    linear=(n==4)&((x[:,20]<.20)|((x[:,19]+x[:,20]<.55)&(x[:,28]<8.)))
    far_rescue=(n==4)&(relative>3.5)&(branch==4)
    return (far_triangle.astype('u1')+2*no_second_edge.astype('u1')+4*linear.astype('u1')+8*far_rescue.astype('u1'))


