"""Read the old R7 development populations. Used for ablation and selection before the new trial."""
from dev8 import *
from ground8 import evalcard
from probe8 import anchor
from shape7 import margin,angle_difference,polygon
@functools.lru_cache(None)
def vertices_dev(a):
    if a in ARMS:return verts(a)
    return read(R7/'design/external.json')['models'][a]['vertices']
def devitems(part='confirm',arms=ARMS,tag=2,partial=True):
    for a in arms:
        for q in devposes(part):
            i=q['id']
            if partial and not dev_path(part,a,i,tag).is_file():continue
            yield a,q,devread(part,a,i,tag)
def dists(b,x):
    if b['n']!=x['n']:return np.array([9.,9.,9.])
    return np.array([math.dist(center(b),center(x))/b['side'],abs(math.log(b['side']/x['side'])),abs(angle_difference(b,x))])
def metric(x):
    return float(np.linalg.norm(x*[1.,.55,.55]))
def describe(a,q,z,tag=2):
    vs=vertices_dev(a);F0=z['frames']
    out=[]
    for j,item in enumerate(z['cards']):
        b=item['box'];pred=item['result']
        score=evalcard(q,vs,item,tag)
        g=dict(arm=a,id=q['id'],h=q['h'],offset=q['offset'],**score,j=j+1,source=b['source'],kind=b['method'],
                n=b['n'],s=b['side'],priority=b.get('priority',0),margin=float(margin(b)),
                **{k:pred.get(k) for k in ['ex','ey','hat_h','ratio','score','gradient','gap','vote','ngood','sides','tone_mad','dominant','spread','med','unc']})
        if pred['accepted']:
            g.update(depth=(1.-pred['ratio'])/max(.002,pred['dominant']),metres=b['side']*(pred['hat_h']+b['source'])/F)
            for k,frame in enumerate(F0):
                p=anchor(item,k)
                opts=[dists(p,x)for x in frame['group']] or [np.ones(3)*9]
                best=min(opts,key=metric)
                d0=opts[0]
                g.update({str(k)+key:v for key,v in dict(ok=frame['ok'],confidence=frame['confidence'],main=metric(d0),
                        min=metric(best),best_d=best[0],distance=d0[0],size=d0[1],turn=d0[2]).items()})
            g.update(both=max(g['0main'],g['1main']),any=min(g['0main'],g['1main']),near=max(g['0min'],g['1min']),
                     good=min(g['0main']if g['0ok']else 9,g['1main']if g['1ok']else 9))
        out.append(g)
    return out
def summary(items):
    for arm in ('all','b','f','v','t'):
        sub=[q for q in items if q['accepted'] and arm in ('all',q['arm'])]
        print(arm,'hits',len(sub),'eligible',sum(q['eligible'] for q in sub),'bad',sum(q['status']=='wrong' for q in sub))
    for k in ['depth','metres','both','any','near','good','score','gap','gradient','s','dominant']:
        print(k,end=' ')
        for sel in (lambda q:q['eligible'],lambda q:q['status']=='wrong',lambda q:q['status']=='hit' and not q['eligible']):
            nums=[q[k]for q in items if q['accepted'] and sel(q)]
            if nums:print(np.round(np.quantile(nums,[0,.025,.5,.975,1]),3),end=' ')
        print()
def collect(part='confirm',arms=ARMS,tag=2):
    items=[]
    for a,q,z in devitems(part,arms,tag):items+=describe(a,q,z,tag)
    table(C/('features_'+part+str(tag)+'.csv'),items);summary(items)
if __name__=='__main__':collect(*sys.argv[1:])
