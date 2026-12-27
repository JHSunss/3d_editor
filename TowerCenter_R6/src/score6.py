"""Scoring stage. Join pose truth only after processing. Distinct first-frame misses and rejections."""
from base6 import *
from jobs6 import folder,spec,verify_lock
from collections import Counter,defaultdict

def base(part,a,r,cm,dz,scenario,mode,version):
    b=clicks(part,a).get(r['id'])
    x,y=(np.array([r['gt_u'],r['gt_v']])-PP)*r['h']/F
    return dict(part=part,arm=a,id=r['id'],cm=cm,dz=dz,scenario=scenario,mode=mode,version=version,
            source='bim' if a in ['b','f'] else 'gs',offered=b is not None,slot=b['rank'] if b else None,
            h_ref=r['h_ref'],r_ref=r['r_ref'],h=r['h'],r=r['offset'],truth_x=x,truth_y=y,
            expected_dx=.01*cm*r['dir'][0],expected_dy=.01*cm*r['dir'][1])

def add(info,result):
    t=dict(info)
    if not t['offered']:
        t.update(status='no_selection',accepted=False,reason='no_selection')
        return t
    q=dict(result)
    t.update(q)
    valid=t['accepted']
    if t['mode']=='negative':
        t['status']='invalid_accept' if valid else 'rejected'
        return t
    if q.get('ratio') is None:
        assert not valid
        t.update(status='rejected')
        return t
    xy=np.array([q['ex'],q['ey']]);truth=np.array([t['truth_x'],t['truth_y']])
    err=float(np.linalg.norm(xy-truth))
    actual=np.array([t['expected_dx'],t['expected_dy']])
    shift=float(np.linalg.norm(np.array([t['move_x'],t['move_y']])-actual))
    h=t['h'];dz=t['dz']
    ck=(np.array([t['click_u'],t['click_v']])-PP)*h/F
    t.update(error=err,status=('hit' if err<=.5+1e-9 else 'wrong') if valid else 'rejected',
             ideal_ratio=h/(h+dz),k_error=abs(q['ratio']-h/(h+dz)),h_error=abs(q['hat_h']-h),move_error=shift,
             original_error=float(np.linalg.norm(ck-truth)),distance_term=float(np.linalg.norm(truth)*abs(q['hat_h']/h-1.)),
             click_term=float(np.linalg.norm(ck-truth)*q['hat_h']/h))
    return t

def extract(batch,part,mode,version,arms=ARMS,preview=False):
    verify_lock(batch,part)
    ref={r['id']:r for r in plan(part)}
    if part=='old' and version=='r5' and mode in ('main','zero'):
        history={}
        for v in rows(D/'archive.csv'):
            if int(v['cm'])!=(15 if mode=='main' else 0):continue
            uid=v['id'];a=v['arm'];click=clicks('old',a)[uid]
            q={k:float(v[k]) for k in ('ratio','hat_h','ex','ey','move_x','move_y','score','gap','fraction')}
            q.update(accepted=v['accepted']=='True',reason='accepted' if v['accepted']=='True' else 'r5_gate',
                click_u=click['u'],click_v=click['v'])
            history[a,uid,int(v['dz'])]=q
    else:history=None
    out=[]
    for a in arms:
        m=clicks(part,a)
        cache=folder(batch,part,mode,version,a)
        for uid,levels in spec(part,mode):
            inp={}
            if uid in m and history is None:
                p=cache/(uid+'.json')
                if preview and not p.is_file():continue
                for r in read(p):
                    assert r['arm']==a and r['id']==uid and r['version']==version
                    inp[r['cm'],r['dz'],r['scenario']]=r
            for cm,scenario in levels:
                for dz in ([2] if mode=='negative' else [2,5]):
                    info=base(part,a,ref[uid],cm,dz,scenario,mode,version)
                    if uid not in m:res=None
                    elif history is None:res=inp[cm,dz,scenario]
                    else:res=history[a,uid,dz]
                    if res is not None:assert abs(res['click_u']-m[uid]['u'])<1.e-6 and abs(res['click_v']-m[uid]['v'])<1.e-6
                    out.append(add(info,res))
    return out
def quant(a,f=.5):
    if not a:return None
    return float(np.percentile(a,100*f))
def pct(j,k):return 100.*j/k if k else None
def summarize(data):
    valid=[r for r in data if r['offered']]
    returns=[r for r in valid if r['accepted']]
    errs=[r['error'] for r in returns if 'error' in r]
    n=len(valid);m=len(returns);counts=Counter(r['status'] for r in valid)
    hits=counts['hit'];wrong=counts['wrong'];invalid=counts['invalid_accept']
    assert hits+wrong+invalid==m
    s=dict(total=len(data),selected=n,miss=len(data)-n,accepted=m,hit=hits,wrong=wrong,rejected=n-m,
        invalid_accept=invalid,rate=pct(hits,n),overall=pct(hits,len(data)),wrong_pct=pct(wrong,n),hit10=sum(e<=.1 for e in errs),
        hit25=sum(e<=.25 for e in errs),p50=quant(errs),p90=quant(errs,.9),p95=quant(errs,.95),maximum=max(errs,default=None))
    for k in ['move_error','h_error','k_error','elapsed_ms']:
        vals=[r[k] for r in (valid if k in ('move_error','elapsed_ms') else returns) if k in r]
        s[k+'_p50']=quant(vals);s[k+'_p90']=quant(vals,.9)
    return s
def groups(data,by):
    col=defaultdict(list)
    for r in data:col[tuple(r[k] for k in by)].append(r)
    return [dict(zip(by,tag),**summarize(group)) for tag,group in col.items()]

def split(data):
    for r in data:
        for kind in ['all',r['source'],r['arm']]:yield dict(**r,view=kind)
def summary(data):
    return groups(list(split(data)),['part','mode','cm','dz','version','view'])
def print_tab(tab):
    for r in tab:
        print(*[str(round(r[k],4)) if isinstance(r[k],float) else r[k] for k in
            'part view mode cm dz version selected hit rejected wrong invalid_accept rate p90 maximum'.split()])
def preview(batch,part,mode,arms):
    out=extract(batch,part,mode,'r6',arms,True)
    tab=summary(out)
    print_tab([r for r in tab if r['view'] in list(arms)+['all']])
    bad=[r for r in out if r['offered'] and r['status'] in ('wrong','rejected','invalid_accept')]
    print(Counter(r['reason'] for r in bad))
    for r in sorted(bad,key=lambda r:-r.get('error',0.))[:14]:
        print(*[round(r[k],3) if isinstance(r.get(k),float) else r.get(k) for k in 'arm id dz reason error score gap vote sides agree kept'.split()])
if __name__=='__main__':preview(*sys.argv[1:4],sys.argv[4:] or ARMS)
