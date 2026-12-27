"""Diagnose the R5 lateral acceptance limit on fixed proposals. This does not extend R5 search."""
from base6 import *
from web6 import data
def evaluate(part):
    source=[q for q in data('scores') if q['part']==part and q['version']=='r5' and q['mode'] in ('main','extra') and q['offered']]
    result=[]
    for cm in (5,15,30):
        for dz in (2,5):
            for a in ['all','b','f','v','t']:
                pool=[q for q in source if q['cm']==cm and q['dz']==dz and a in ('all',q['arm'])]
                widths=[];caps=0;changed=[];wide_ideal=0
                for q in pool:
                    true_width=clicks(part,q['arm'])[q['id']]['side']*q['h']/F
                    widths.append(true_width)
                    wide_ideal+=int(cm*.01/true_width>=.31)
                    caps+=int(q['relative_shift']>=.31)
                    pass_all_except_cap=.11<q['ratio']<.96 and q['score']>=.33 and q['fine']>=.30 and q['fraction']>=.4 and q['gap']>=.035
                    if pass_all_except_cap and not q['accepted']:changed.append(q)
                old=sum(q['status']=='hit' for q in pool);risk=sum(q['status']=='wrong' for q in pool)
                extra=sum(q['error']<=.50+1e-9 for q in changed)
                result.append(dict(arm=a,cm=cm,dz=dz,selected=len(pool),side_median=float(np.median(widths)),
                    ideal_exceeds_gate=wide_ideal,computed_exceeds_gate=caps,r5_hits=old,r5_wrong=risk,
                    additionally_accepted=len(changed),hits_without_gate=old+extra,wrong_without_gate=risk+len(changed)-extra))
    table(D/'r5_lateral_limit.csv',result)
if __name__=='__main__':evaluate(sys.argv[1])
