"""Derive scalar development diagnostics separately from the input-only rule."""
from diagnose8 import *
from support8 import annotate
def builddata(part,arms,tag=2):
    st=time.perf_counter();records=[]
    for a,q,obs in devitems(part,arms,tag,False):
        vs=vertices_dev(a)
        by={x['rank']:x for x in annotate(obs,F)}
        for card in obs['cards']:
            b=card['box'];c=b['rank'];z=evalcard(q,vs,card,tag)
            record=dict(arm=a,id=q['id'],h=q['h'],offset=q['offset'],**z,rank=c,origin=b['source'],n=b['n'])
            if c in by:record.update(by[c])
            records.append(record)
    table(C/('probes_'+part+str(tag)+'.csv'),records)
    print(part,len(records),Counter(x['status']for x in records),round(time.perf_counter()-st,1),flush=True)
if __name__=='__main__':
    for s in sys.argv[1:]:
        part=s.split(':')[0];tag=int(s.split(':')[1])if ':' in s else 2
        builddata(part,[f'S{j:02d}'for j in range(1,13)] if part=='external' else ARMS,tag)
