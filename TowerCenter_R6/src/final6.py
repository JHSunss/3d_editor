"""R6 release estimator. Accept a partially occluded outline only with independent strong sides.
The output coordinates are an estimate relative to the first camera, not a map position.
"""
import numpy as np
from register6 import locate as register
from matcher6 import combine

def direct_edges(profile,sensitivity):
    # leave-one-out means are invertible to the original per-side means
    grid,features,patch,loo=profile
    n=loo.shape[1]
    by_side=loo.sum(axis=1,keepdims=True)-(n-1)*loo
    centre=int(np.argmax(combine(features)))
    radius=sensitivity*grid/(1-grid)
    distance=np.abs(radius-radius[centre])
    alt=by_side[distance>.30,:].max(axis=0,initial=0.)
    values=by_side[centre]
    separation=values-alt
    displacement=distance[by_side.argmax(0)]
    independent=(values>=.50)&(separation>=.10)&(displacement<=.10)
    return int(independent.sum()),values,separation,displacement

def locate(first,second,box,principal,f,dz,details=False):
    result=register(first,second,box,principal,f,dz,details=True)
    result['recovered']=False
    if '_profile' not in result:return result
    sensitivity=np.linalg.norm(np.array([box['u'],box['v']])-principal)*float(dz)/float(f)
    count,val,gap,dist=direct_edges(result['_profile'],sensitivity)
    result['direct']=count
    # A single unreliable side may dominate several leave-one-out trials.
    # Require the other sides to support the optimum individually and independently
    # of that side. No motion, appearance, distinctness or coverage veto is lifted.
    if (result['reason']=='stability' and result['agree']>=5 and result['gap']>=.10 and
         result['sides']>=box['n']-1 and result['gradient']>=.16 and count>=box['n']-1):
        result.update(recovered=True,reason='accepted',accepted=True)
    if details:result['_side_scores']=(val,gap,dist)
    else:result.pop('_profile')
    return result
