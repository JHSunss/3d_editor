"""Second pass within the same two photographs. Never change the operator's click."""
import numpy as np
from probe8 import measure_card,anchor
from shape7 import similar,eligible_image,shape,from_offsets,profiles,apothem
from contour8 import contour
from pool8 import need_search,filter_pool,signals

def boundary_variants(first,second,c):
    """Project the two measured edge profiles to a common normalized side.
    Seek a shared energy peak and a second supported inner edge, if present.
    An invisible side contributes only the median given by the other members.
    """
    b=c['box'];ratio=apothem(b['n'])
    du,a,wa=profiles(first,anchor(c,0))
    _,z,wz=profiles(second,anchor(c,1))
    w=wa+wz
    both=(a*wa+z*wz)/np.maximum(.50,w)
    support=.76*both+.24*np.minimum(a,z)
    proposals=[]
    peaks=[('stereo',0.,.065)]
    if b['n']==3:
        # A lower level can form a strong concentric triangle. The inner
        # edge must be tracked in the image; no deterministic resize is used.
        peaks.append(('inset',-.19*ratio,.046))
    for label,mean,sigma in peaks:
        allowed=abs(du-mean)<=1.55*sigma
        quality=np.where(allowed[None,:],support-.115*((du-mean)/sigma)**2,-1.)
        k=np.argmax(quality,axis=1)
        ix=np.arange(b['n'])
        ok=(support[ix,k]>=.145)&(w[ix,k]>.45)
        if ok.sum()<b['n']-1:continue
        offset=du[k]
        typical=np.median(offset[ok])
        adjusted=np.where(ok,.78*offset+.22*typical,typical)
        new=from_offsets(b,adjusted,label)
        new.update(source=b['source'],parent=b['rank'])
        proposals.append(new)
    return proposals

def propose_extra(first,upper,z,base,rise):
    if not need_search(base):return []
    old=[c['box']for c in z['cards']]
    result=[]
    def add(b,close=False):
        if not eligible_image(b,1920,1080):return
        for prev in result+old:
            if similar(b,prev,.020 if close else .040,.035 if close else .065,.042):return
        result.append(dict(b,rank=len(old)+len(result)+1))
    if base:
        a=base[0];c=z['cards'][a['rank']-1]
        for b in boundary_variants(first,upper,c):add(b,True)
    options=z['frames']
    for k in range(5):
        for j in [0,1]:
            if k>=len(options[j]['group']):continue
            base_box=options[j]['group'][k]
            if base and base_box['n']!=base[0]['n']:continue
            b=dict(**shape(base_box),source=(rise if j else 0),priority=base_box['rank'],method='reopened')
            add(b)
    return result[:7]
def expand(first,upper,z,pp,f,rise):
    pool=filter_pool(signals(z,f))
    extra=[]
    for b in propose_extra(first,upper,z,pool,rise):
        c=measure_card(first,upper,b,pp,f,rise);q=c['result']
        if q['accepted'] and (1.-q['ratio'])/max(.002,q['dominant'])>=1.30:
            c['lines']=contour(first,upper,c)
        extra.append(c)
    return extra
