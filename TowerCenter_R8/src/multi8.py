"""Optional R8-B additional scale review, separate from the two original trials.
A lone foreground peak in an intact picture is challenged only when at least
three measured contours across both exposures independently favour another scale.
"""
import math
from consensus8 import revise
from center8 import shortlist
def multiple(signals):
    regular,info=revise(signals)
    if info or not regular:return regular,info,None
    pool=[x for x in signals if x['rank']<=5 and x['rho']>=1.40]
    if len(pool)<4:return regular,None,None
    top=max(pool,key=lambda r:r['rho'])
    if top not in regular or top['own']<=.20 or top['low_margin']<.10:return regular,None,None
    if any(x is not top and x['rho']>.94*top['rho']for x in pool):return regular,None,None
    rest=[x for x in pool if x is not top]
    def cohort(c):
        return [y for y in rest if y['n']==c['n'] and abs(math.log(y['rho']/c['rho']))<=.03]
    def corroborated(g):
        return len(g)>=3 and len({q['origin'] for q in g})==2 and any(x['source_ok']and x['own']<.001 for x in g)
    trials=[cohort(c)for c in rest]
    valid=[q for q in trials if corroborated(q)]
    if not valid:return regular,None,None
    cluster=max(valid,key=lambda s:(len(s),min(x['rho']for x in s)))
    report=dict(peak=top['rank'],voters=[a['rank'] for a in cluster])
    reconsidered=shortlist([a for a in signals if a['rho']<=.94*top['rho']])
    # Only release the secondary plane if a member is itself a viable selection.
    if not any(q in reconsidered for q in cluster):reconsidered=[]
    return reconsidered,None,report
