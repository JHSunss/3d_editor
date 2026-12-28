"""Rank-limited development shortlist. Inputs are only the two images' polygons and pixels."""
from shape7 import original,pack,margin,create
from families7 import options

def elevate(q,level):
    return None if q is None else dict(q,source=level,method='upper_'+q['method'])
def setup_menu(low,high=None,level=2):
    m=low['r6']
    is_quad=(m and m[0]['n']==4) or (len(m)>3 and m[3]['n']==4 and sum(x['n']==4 for x in m)>=3)
    if not m:is_quad=False
    inlet=low.get('tri_balanced')
    extra=low.get('tri_perimeter')
    if is_quad:
        extra=m[3] if len(m)>3 else None
    def keep(k,*new):return pack(m[:k]+list(new)+m[k:])
    out=dict(r6=m,shrink=keep(4,low.get('tri_plain80')),regular=keep(4,inlet),single=keep(3,inlet,extra))
    if high is None:return out
    up=[elevate(q,level) for q in high['r6']]
    p=up[0] if up else None;alt=elevate(high.get('tri_balanced'),level)
    supplement=extra if is_quad else inlet
    candidate=keep(3,p,supplement)
    out['pair']=candidate
    out['partial']=candidate
    out['one_upper']=keep(4,p)
    out['only_upper']=pack(up)
    out['twin']=keep(3,p,alt if m and margin(m[0])<.0 else supplement)
    return out
def build(lower,lower_rows,upper=None,upper_rows=None,dz=2):
    low=options(lower,lower_rows)
    high=options(upper,upper_rows) if upper is not None else None
    return setup_menu(low,high,dz)
