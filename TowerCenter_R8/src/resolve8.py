"""R8-B confirmation and auditable replays. R8-A files and ledgers remain unchanged.
The optional shortcut uses necessary conditions of the specified consensus check
and only measured data, never reference shapes or positional errors.
"""
from lockb8 import locked_b
from base8 import *
from consensus8 import revise,prepare_full
from center8 import complete,filter_pool,signals,need_search,expand
from review8 import source,spec,dest,scoring,workflow,probe_path,aligned_pair,NOMINAL,TILT,TRANSFER
from tables8 import records,one,summary,breakdown,pairs,packed_rows
from ground8 import EYE
import gzip
CASES=NOMINAL+TILT+TRANSFER+['repeat8']
def repeat_case(a,q):
    p=probe_path('repeat8',a,q['id'])
    z=read(p)
    visible=filter_pool(signals(z,F))
    need=len(z['cards'])==5 and need_search(visible) and not any(x['low_margin']<0 for x in visible)
    more=expand(*aligned_pair('repeat8',a,q['id'],2),z,PP,F,2) if need else []
    cards,s,m=workflow(z,more)
    decision,info=revise(s)
    m['r8b']=[x['rank'] for x in decision]
    # Same camera, displacement and metric definition as main; a different pose draw.
    r=scoring('main',a,q,verts(a),'BIM' if a in 'bf' else '3DGS',(cards,s,m))
    r.update(case='repeat8',consensus=info)
    return r
def repeat(arms):
    locked_b()
    for a in arms:
        start=time.perf_counter()
        for j,q in enumerate(poses8('repeat8'),1):
            p=dest('repeat8',a,q['id'])
            if not p.exists():save(p,repeat_case(a,q))
            if j%72==0 or j==1:print('confirmed',a,j,round(time.perf_counter()-start,1),flush=True)
def could_change(r):
    items=[];top=0.
    for c in r['cards']:
        v=c['features']
        if not c['accepted'] or not v:continue
        top=max(top,v['rho'])
        if c['box']['rank']>5:continue
        if v['rho']>=1.4 and v['source_ok'] and v['other_ok'] and v['own']<.001 and v['opp']<=.15 and v.get('boundary',0)>=.35:
            items.append(c)
    for x in items:
        if x['box']['source']:continue
        for y in items:
            if not y['box']['source']:continue
            if x['box']['n']!=y['box']['n']:continue
            a=x['features']['rho'];b=y['features']['rho']
            if abs(math.log(a/b))<=.03 and top>math.sqrt(a*b)/.94:return True
    return False
def replay(r,q):
    case=r['case'];a=r['arm'];part,tag=spec(case)
    if case in NOMINAL:im=aligned_pair(part,a,r['id'],tag)
    else:
        from attitude8 import correct,rawpair
        im,obs=correct(case,rawpair(case,a,q),q)
        assert im is not None
    new,info,z,more=prepare_full(*im,PP,F,dz8(tag))
    cards,s,menus=workflow(z,more)
    assert menus==r['menus'],(case,a,q['id'],'prior menu mismatch')
    for ca,ref in zip(cards,r['cards'],strict=True):
        for k in ('n','source','side','u','v','theta','rank'):
            assert abs(ca['box'][k]-ref['box'][k])<1.e-5
        assert ca['result']['accepted']==ref['accepted']
        if ca['result']['accepted']:
            for k in ['ex','ey']:assert abs(ca['result'][k]-ref['measurement'][k])<.0002
    return [x['box']['rank']for x in new],info
def pathset(case):
    return C/'post'/case
def dataset(case):
    if case=='repeat8':
        for a in ARMS:
            for q in poses8('repeat8'):
                r=read(dest(case,a,q['id']))
                assert could_change(r) or (r['menus']['r8b']==r['menus']['r8'] and not r['consensus'])
                yield r
        return
    for a,q,v,family in source(case):
        r=read(dest(case,a,q['id']))
        assert r['arm']==a and r['id']==q['id'] and r['n']==len(v) and r['case']==case
        r['consensus']=None
        if could_change(r):
            p=C/'changes'/case/a/(q['id']+'.json')
            if not p.is_file():
                selected,info=replay(r,q)
                save(p,dict(selected=selected,info=info))
            c=read(p)
            r['menus']['r8b']=c['selected'];r['consensus']=c['info']
        else:r['menus']['r8b']=r['menus']['r8']
        yield r
def process_case(case):
    start=time.perf_counter()
    items=list(dataset(case));folder=pathset(case);folder.mkdir(parents=True,exist_ok=True)
    versions=['r7','r8','r8b','retain','basic','pool','foreground','plane','preview']
    trial={k:[one(q,k)for q in items]for k in versions}
    scores=[];comparisons=[]
    for ver,ls in trial.items():
        for key,group in breakdown(ls).items():
            if key.startswith('V8-') and ver not in ('r7','r8','r8b'):continue
            if key not in ('all','pole','absent')and ver not in ('r7','r8','r8b','retain'):continue
            r=dict(case=case,group=key,policy=ver,**summary(group))
            if ver=='r8b':r.update(extra_tested=sum(q['extra_tested']for q in group))
            scores.append(r)
            if key in ('all','absent','pole') and ver in ('r7','r8','r8b'):
                print(case,key,ver,*[r[k]for k in ('total','hit','wrong','exposed','type_risk','safe_hit','first_eligible','any_output')],
                  round((r['p90']or 0)*100,2),flush=True)
    for left,right in [('r7','r8'),('r7','r8b'),('r8','r8b')]:
        other=breakdown(trial[right])
        for key,group in breakdown(trial[left]).items():
            if group[0]['target_n']>0:comparisons.append(dict(case=case,group=key,left=left,right=right,**pairs(group,other[key])))
    table(folder/'summary.csv',scores)
    # Absent scenes have no positive pairs, so only their menu controls are exported.
    if comparisons:table(folder/'pair.csv',comparisons)
    table(folder/'trials.csv',(q for p in versions[:5] for q in trial[p]))
    def flatten():
        for r in items:
            for q in packed_rows([r]):
                k=r['menus']['r8b'];q['order_r8b']=k.index(q['rank'])+1 if q['rank'] in k else 0
                yield q
    table(folder/'buttons.csv',flatten())
    if case in TILT+TRANSFER:
        out=[]
        for q in items:
            rec={k:q[k]for k in ('case','arm','id','family','n','h','r','active')}
            for k,v in q['alignment'].items():
                if not k.startswith('correction'):rec[k]=v
            if q['active']:rec.update(tilt1=q['residual_angle'][0],tilt2=q['residual_angle'][1],relative=q['shift_angle'])
            out.append(rec)
        table(folder/'orientation.csv',out)
    if case in ('main','border','transfer','repeat8','reverse','world'):
        clicks=[]
        for policy in ('r7','r8','r8b'):
            for criterion in ('strict','eligible','loose','overlap'):
                r=[one(z,policy,criterion)for z in items if z['n']]
                clicks.append(dict(case=case,policy=policy,criterion=criterion,**summary(r)))
        table(folder/'clicks.csv',clicks)
    with gzip.open(folder/'cases.jsonl.gz','wt',encoding='utf8',compresslevel=4)as f:
        for r in items:f.write(json.dumps(r,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')
    print('end',case,len(items),'pair tests',sum(could_change(r) for r in items),'votes',sum(bool(r['consensus'])for r in items),
          'changed',sum(r['menus']['r8']!=r['menus']['r8b']for r in items),round(time.perf_counter()-start,1),flush=True)
def join():
    for case in CASES:assert (pathset(case)/'cases.jsonl.gz').exists(),case
    for name in ['summary','pair','trials','buttons','orientation','clicks']:
        files=[pathset(case)/(name+'.csv') for case in CASES]
        # Stream records instead of retaining all camera rows in memory.
        keys=[]
        for p in files:
            if not p.exists():continue
            with p.open(encoding='utf-8-sig')as f:
                for col in next(csv.reader(f)):
                    if col not in keys:keys.append(col)
        tmp=D/(name+'.writing')
        with tmp.open('w',encoding='utf-8-sig',newline='')as out:
            w=csv.DictWriter(out,fieldnames=keys);w.writeheader()
            for p in files:
                if p.is_file():w.writerows(rows(p))
        tmp.replace(D/(name+'.csv'))
    with (D/'cases.jsonl.gz').open('wb')as f:
        for case in CASES:f.write((pathset(case)/'cases.jsonl.gz').read_bytes())
if __name__=='__main__':
    locked_b()
    if sys.argv[1]=='repeat':repeat(sys.argv[2])
    elif sys.argv[1]=='collect':
        for case in sys.argv[2:] or CASES:process_case(case)
    elif sys.argv[1]=='merge':join()
