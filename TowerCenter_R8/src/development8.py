"""Logged development alternatives; excludes the two new confirmation draws."""
from base8 import D,C,table
from stats8 import grouped
from pool8 import filter_pool
from budget8 import choose
from center8 import shortlist
from consensus8 import revise
def variants(old,new):
    # Empty columns in the rectangular CSV denote fields absent from the original record.
    present=lambda q:{k:v for k,v in q.items() if v is not None}
    known=[present(q)for q in old if q['accepted']]
    extension=known+[present(q)for q in new if q['accepted']]
    return dict(r7=old,matcher_only=known,depth=[x for x in known if x['rho']>=1.40],
        strict_views=choose(known,'strict','original',5,False),one_anchor=choose(known,'lead','original',5,False),
        proposed_3=choose(known,'clip','original',3,True,.04),contour=filter_pool(known),
        no_extra=shortlist(known),retain=shortlist(extension,'retain'),r8=shortlist(extension),r8b=revise(extension)[0])
def trial(part):
    orig=grouped('plus_'+part);add=grouped('new_'+part)
    allrows={}
    for key,q in orig.items():
        negative=key[0] in ('S03','S07')
        choices=variants(q,add.get(key,[]))
        for name,shown in choices.items():
            if name not in allrows:allrows[name]=dict(development_set=part,policy=name,positive=0,hit=0,wrong=0,
                exposed=0,type_risk=0,head_ok=0,total_buttons=0,no_target=0,outputs_without_target=0)
            r=allrows[name]
            if negative:
                r['no_target']+=1;r['outputs_without_target']+=int(any(c['accepted'] for c in shown))
                continue
            r['positive']+=1;r['total_buttons']+=len(shown)
            z=next((c['status']for c in shown if c['eligible']),None)
            r['hit']+=int(z=='hit');r['wrong']+=int(z=='wrong')
            r['head_ok']+=int(bool(shown)and shown[0]['eligible'])
            r['exposed']+=int(any(c['status']=='wrong' for c in shown))
            r['type_risk']+=int(any(c['accepted'] and not c['correct_type']for c in shown))
    return list(allrows.values())
if __name__=='__main__':
    out=sum((trial(k)for k in ('confirm','edge_hold','external')),[])
    table(D/'development.csv',out)
    for r in out:
        if r['policy']in ('r7','r8','r8b'):print(r['development_set'],r['policy'],r['hit'],r['exposed'],r['outputs_without_target'])
