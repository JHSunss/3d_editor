"""Release checks based only on match statistics. The numeric confidence is not a probability."""
from matcher6 import decide,locate6
def final_reason(q):
    before=decide(q)
    if before!='accepted':return before
    if q['sides']<q['n']-1:return 'coverage'
    if q['gradient']<.16:return 'edges'
    return 'accepted'

def review(info):
    out=dict(info)
    reason=final_reason(out)
    out.update(reason=reason,accepted=reason=='accepted')
    return out

def locate(first,second,box,principal,f,dz,details=False):
    return review(locate6(first,second,box,principal,f,dz,details))
