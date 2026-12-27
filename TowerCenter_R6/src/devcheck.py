"""Replay alternative evidence rules on cached R5 observations only."""
from score6 import *
from gate6 import final_reason
def study(modes):
    complete=[]
    for mode in modes:
        group=extract('dev1','old',mode,'r6',ARMS,True)
        counts=Counter()
        for r in group:
            if not r['offered']:continue
            reason=final_reason(r)
            kind=('abstain' if reason!='accepted' else ('invalid' if mode=='negative' else ('hit' if r['error']<=.5 else 'wrong')))
            field=mode+'-'+str(r['dz']) if mode!='negative' else r['scenario']
            counts[field,'all']+=1;counts[field,kind]+=1
            if kind=='abstain' and r['accepted']:counts[field,'changed']+=1
            if kind=='wrong' or kind=='invalid' or (r['accepted'] and reason!='accepted'):
                print(field,r['arm'],r['id'],kind,reason,*[round(r[k],3) if k in r else '-' for k in ['error','gradient','score','gap','vote','sides']])
            complete.append(dict(mode=mode,scenario=r['scenario'],arm=r['arm'],id=r['id'],dz=r['dz'],first=r['status'],review=kind,new_reason=reason))
        for label in sorted({k[0] for k in counts}):print(label,{k[1]:v for k,v in counts.items() if k[0]==label})
    return complete
if __name__=='__main__':
    data=study([s for s in sys.argv[1:] if s!='export'])
    if 'export' in sys.argv:table(D/'gate_development.csv',data)
