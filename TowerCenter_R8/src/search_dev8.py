"""Replay the second pass on old image pairs only. Include failed and unsupported clicks."""
from feature8 import *
from pool8 import signals,need_search,filter_pool
from retry8 import expand
def recall(part,a,i,tag=2):
    z=devread(part,a,i,tag)
    p=C/'lines'/part/str(tag)/a/(i+'.json')
    lines=read(p) if p.exists() else {}
    for c in z['cards']:
        x=lines.get(str(c['box']['rank']))
        if x:c['lines']=x
    return z
def second(part,arms,tag=2):
    out=[];st=time.perf_counter();count=0
    for a in arms:
        for q in devposes(part):
            i=q['id'];p=C/'second'/part/str(tag)/a/(i+'.json')
            if p.exists():out.extend(read(p));continue
            z=recall(part,a,i,tag);base=filter_pool(signals(z,F))
            if not need_search(base):continue
            im=[pic(oldfile(part,a,i,t))for t in [0,tag]]
            more=expand(*im,z,PP,F,dz8(tag))
            if not more:continue
            count+=len(more)
            allobs=dict(z,cards=z['cards']+more)
            pred={x['rank']:x for x in signals(allobs,F)}
            added=[]
            for c in more:
                b=c['box'];value=evalcard(q,vertices_dev(a),c,tag)
                r=dict(arm=a,id=i,h=q['h'],offset=q['offset'],**value,rank=b['rank'],n=b['n'],
                  origin=b['source'],method=b['method'])
                if value['accepted']:r.update(pred[b['rank']])
                added.append(r)
            save(p,added);out.extend(added)
        print(part,a,'cards',len(out),round(time.perf_counter()-st,1),flush=True)
    table(C/('probes_new_'+part+str(tag)+'.csv'),out)
if __name__=='__main__':
    for s in sys.argv[1:]:
        part=s.split(':')[0];tag=int(s.split(':')[1])if ':' in s else 2
        second(part,[f'S{j:02d}'for j in range(1,13)]if part=='external'else ARMS,tag)
