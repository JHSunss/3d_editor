"""Development-only summaries from independently labelled button outcomes."""
import csv,math,collections as co,statistics
from pathlib import Path
C=Path(__file__).resolve().parents[1]/'cache'
def parse(s):
    if s=='True':return True
    if s=='False':return False
    if s=='':return None
    try:return int(s)
    except ValueError:
        try:return float(s)
        except ValueError:return s
def readtab(p):
    with open(p,encoding='utf-8-sig',newline='')as f:return [{k:parse(v)for k,v in row.items()} for row in csv.DictReader(f)]
def grouped(part,tag=2):
    rows=readtab(C/('probes_'+part+str(tag)+'.csv'))
    groups=co.defaultdict(list)
    for x in rows:groups[x['arm'],x['id']].append(x)
    return dict(groups)
def aggregate(groups,callback):
    r=co.Counter();errors=[];first_errors=[]
    for (a,i),rows in groups.items():
        sel=callback([q for q in rows if q['accepted']])
        if a in ('S03','S07'):
            r['neg_n']+=1;r['neg']+=bool(sel)
            continue
        r['n']+=1
        if not sel:continue
        r['output']+=1;r['count']+=len(sel)
        pos=[x for x in sel if x['eligible']]
        over=[x for x in sel if x['status']=='wrong']
        diff=[x for x in sel if not x['correct_type']]
        r['hit']+=bool(pos and pos[0]['status']=='hit')
        r['wrong']+=bool(pos and pos[0]['status']=='wrong')
        r['bad']+=bool(over)
        r['bad_slots']+=len(over)
        r['type']+=bool(diff)
        r['unsafe']+=bool(over or diff)
        r['goodset']+=bool(pos and not over and not diff)
        r['exact']+=bool(len(pos)==len(sel)and not over)
        r['head_ok']+=int(sel[0]['eligible'])
        r['head_bad']+=int(sel[0]['status']=='wrong')
        r['head_type']+=int(not sel[0]['correct_type'])
        if pos:errors.append(pos[0]['error_m'])
        first_errors.append(sel[0]['error_m'])
    r['mean']=round(r['count']/max(1,r['output']),3)
    r['p90']=round(statistics.quantiles(errors,n=10,method='inclusive')[8]*100,3)if len(errors)>1 else None
    return r
def line(r):
    return tuple(r[k]for k in 'hit output bad type goodset exact head_ok head_bad mean p90 neg'.split())
def defaults(groups):
    from budget8 import choose
    print('hit output bad type goodset exact head_ok head_bad mean p90 neg')
    for s in ['clear','depth','strict','lead','two','clip','cluster']:
        print(s,line(aggregate(groups,lambda g:choose(g,'clip' if s=='cluster' else s,'original',5,s=='cluster'))))
    for mode in ['original','strength','head','medoid','balance','match']:
        for k in (3,2):
            print(mode,k,line(aggregate(groups,lambda g:choose(g,'clip',mode,k,True,.04))))
if __name__=='__main__':
    import sys
    for part in sys.argv[1:]:
        print(part);defaults(grouped(part))
