"""Common evidence inputs for the public report and the timeline. No ranking code."""
from pathlib import Path
import gzip,hashlib,csv,collections as co,math,json,statistics as st
ROOT=Path(__file__).resolve().parents[1];C=ROOT/'cache';A=ROOT/'design';E=ROOT/'evidence';D=ROOT/'results'
def val(x):
    if not x:return None
    if x in ['True','False']:return x=='True'
    try:return int(x)
    except ValueError:
        try:return float(x)
        except ValueError:return x
def readtab(p):
    with open(p,encoding='utf-8-sig',newline='')as f:return [{k:val(v)for k,v in row.items()} for row in csv.DictReader(f)]
def table(p,data):
    data=list(data)
    with open(p,'w',encoding='utf-8-sig',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for q in data for k in q)))
        w.writeheader();w.writerows(data)
def pct(x,n):return 100*x/n if n else None
def p90(x):return st.quantiles(x,n=10,method='inclusive')[8] if len(x)>1 else (x[0] if x else None)
def subset(case,tag='summary'):
    path=C/'post'/case/(tag+'.csv')
    if path.exists():return readtab(path)
    return [r for r in readtab(D/(tag+'.csv'))if r['case']==case]
def ledger(case):
    f=C/'post'/case/'cases.jsonl.gz'
    with gzip.open(f if f.exists()else D/'cases.jsonl.gz','rt',encoding='utf8')as z:
        for line in z:
            r=json.loads(line)
            if r['case']==case:yield r
def codes():
    a=readtab(D/'replay_r3_r6.csv')
    b=[q for q in subset('main','trials') if q['policy'] in ['r7','r8','r8b']]
    ls=[]
    for group in ['all','BIM','3DGS','b','f','v','t']:
        def keep(r):return group in ('all',r['arm'],'BIM'if r['arm']in ('b','f') else '3DGS')
        for k in ['r3','r4','r5','r6','r7','r8','r8b']:
            pool=[r for r in a if keep(r) and 'r'+str(r['version'])==k] if k in ('r3','r4','r5','r6') else [r for r in b if keep(r)and r['policy']==k]
            ctr=co.Counter(r['status'] for r in pool)
            err=[r['error_m']for r in pool if r['accepted']]
            assert len(pool)==(864 if group=='all' else 432 if group in ('BIM','3DGS')else 216)
            ls.append(dict(group=group,version=k,type='image_equivalent' if k in ('r3','r4')else 'metric',
                n=len(pool),hit=ctr['hit'],wrong=ctr['wrong'],missing=ctr['missing'],rejected=ctr['rejected'],rate=pct(ctr['hit'],len(pool)),
                p50=st.median(err),p90=p90(err),maximum=max(err),accepted=len(err)))
    table(D/'shared_replay.csv',ls)
    return ls
def budgets():
    answers=[]
    for case in ['main','repeat8','border','transfer']:
        ls=[q for q in ledger(case) if q['n']]
        for v in ['r7','r8','r8b']:
            for limit in ([1,2,3,4,5,'same_count','same_count_accepted']if v=='r7' else [1,2,3,4]):
                h=n=bad=shape=anyrisk=eligible=missing=slots=0;err=[]
                for q in ls:
                    m=[q['cards'][j-1]for j in q['menus'][v]]
                    k=len(q['menus']['r8b']) if isinstance(limit,str)else limit
                    if limit=='same_count_accepted':m=[c for c in m if c['accepted']]
                    trial=m[:k];n+=len(trial);slots+=bool(trial)
                    sel=next((c for c in trial if c['eligible']),None)
                    if sel and sel['accepted']:err.append(sel['error_m'])
                    if not sel:missing+=1
                    if sel and sel['status']=='hit':h+=1
                    harmful=any(c['status']=='wrong'for c in trial)
                    wrong_n=any(c['accepted']and not c['correct_type']for c in trial)
                    bad+=harmful;shape+=wrong_n;anyrisk+=harmful or wrong_n
                    eligible+=bool(trial)and all(c['eligible'] and c['status']=='hit' for c in trial)
                answers.append(dict(case=case,version=v,limit=limit,total=len(ls),hit=h,missing=missing,any_offer=slots,options=n,
                    mean=n/len(ls),exposed=bad,type_wrong=shape,risky=anyrisk,all_eligible=eligible,p90=p90(err)))
    table(D/'length_ablation.csv',answers)
def intervals():
    import numpy as np
    rng=np.random.default_rng(8214522);result=[]
    for case in ['main','repeat8','border','transfer']:
        data=[s for s in subset(case,'trials') if s['target_n'] and s['policy'] in ['r7','r8','r8b']]
        m={(s['arm'],s['id'],s['policy']):s for s in data}
        cluster=co.defaultdict(list)
        for s in data:
            if s['policy']!='r7':continue
            cluster[s['arm'] if case=='transfer'else s['id']].append(s)
        idx=co.defaultdict(list);groups=list(cluster.values())
        for j,g in enumerate(groups):
            key=g[0]['family'] if case=='transfer' else (g[0]['h_ref'],g[0]['r_ref'])
            idx[key].append(j)
        assert len({len(bucket) for bucket in groups})==1
        picks=np.concatenate([rng.choice(v,(5000,len(v)))for v in idx.values()],1)
        for name,l,r in [('r8-r7','r7','r8'),('r8b-r7','r7','r8b'),('r8b-r8','r8','r8b')]:
            for field in ['hit','unsafe','safe_hit','first_eligible','n_shown']:
                def metric(o,col):
                    q=m[o['arm'],o['id'],col];return int(q['status']=='hit'if field=='hit'else q[field])
                delta=np.array([sum(metric(o,r)-metric(o,l)for o in bucket)/len(bucket)for bucket in groups])*(1 if field=='n_shown' else 100)
                sample=delta[picks].mean(axis=1)
                lo,hi=np.quantile(sample,[.025,.975])
                result.append(dict(case=case,comparison=name,field=field,clusters=len(groups),repetitions=5000,
                   delta=float(delta.mean()),low=float(lo),high=float(hi),unit='options' if field=='n_shown' else 'pp'))
    table(D/'paired_intervals.csv',result)
def sensitivity():
    out=[]
    for case in ['main','z5','repeat8']:
        ls=subset(case,'trials')
        for version in ['r7','r8','r8b']:
            ss=[s for s in ls if s['policy']==version and s['accepted']]
            for bias in [-.25,-.1,0.,.1,.25]:
                es=[math.hypot(s['ex']*(1+bias/s['dz'])-s['truth_x'],s['ey']*(1+bias/s['dz'])-s['truth_y'])for s in ss]
                out.append(dict(case=case,policy=version,bias=bias,n=len(es),p90=p90(es),worst=max(es),wrong=sum(x>.500000001 for x in es)))
    table(D/'altitude.csv',out)
def attitude():
    data=readtab(D/'orientation.csv');out=[]
    for case in ['same','relative','reverse','stable','world','datum','sitesame','sitereverse']:
        ls=[r for r in data if r['case']==case and r['n']>0]
        a=[r for r in ls if r['active']]
        ans=dict(case=case,total=len(ls),aligned=len(a),rejected=len(ls)-len(a))
        for k in ['tilt1','tilt2','relative','estimated_deg']:
            v=[q[k]for q in a]
            ans.update({k+'_p50':st.median(v),k+'_p90':p90(v),k+'_max':max(v)})
        out.append(ans)
    table(D/'turn_angles.csv',out)
def contrast():
    ls=[]
    for case in ['main','repeat8','transfer','z5','drift','border','blank','same','reverse','stable','world','relative','datum','sitesame','sitereverse']:
        for r in ledger(case):
            if not r.get('consensus'):continue
            ids=r['consensus']
            old=','.join(map(str,r['menus']['r8']))
            new=','.join(map(str,r['menus']['r8b']))
            def sel(k):
                a=[r['cards'][j-1]for j in r['menus'][k]]
                return next((q['status']for q in a if q['eligible']),'missing'),any(q['status']=='wrong'for q in a)
            x,y=sel('r8'),sel('r8b')
            ls.append(dict(case=case,arm=r['arm'],id=r['id'],votes=','.join(map(str,ids['votes'])),
                scale=ids['scale'],removed=','.join(map(str,ids['removed'])),order_A=old,order_B=new,changed=old!=new,
                status_A=x[0],status_B=y[0],risk_A=x[1],risk_B=y[1]))
    table(D/'scale_changes.csv',ls)
if __name__=='__main__':
    import sys
    if 'initial'in sys.argv:print(codes()[:7])
    else:codes();budgets();intervals();sensitivity();attitude();contrast()
