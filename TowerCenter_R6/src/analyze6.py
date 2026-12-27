"""Matched trial analysis. This stage runs only after the score rule is fixed."""
from score6 import *
def trial_id(q):
    return (q['part'],q['arm'],q['id'],q['mode'],q['cm'],q['dz'],q['scenario'])
def pairwise(out):
    lookup={trial_id(q):q for q in out if q['version']=='r5'}
    report=[]
    for q in out:
        if q['version']!='r6' or trial_id(q) not in lookup:continue
        b=lookup[trial_id(q)]
        assert b['offered']==q['offered'] and b.get('click_u')==q.get('click_u') and b.get('click_v')==q.get('click_v')
        columns=['part','arm','id','mode','cm','dz','scenario','source','h_ref','r_ref','offered','slot']
        report.append(dict(**{k:q[k] for k in columns},r5=b['status'],r6=q['status'],reason=q['reason'],
                error5=b.get('error'),error6=q.get('error'),k5=b.get('ratio'),k6=q.get('ratio'),
                score=q.get('score'),gap=q.get('gap'),agree=q.get('agree'),kept=q.get('kept')))
    return report

def pairs_summary(pairs):
    groups_=defaultdict(list)
    for q in split(pairs):
        if q['mode']=='negative':continue
        groups_[q['part'],q['mode'],q['cm'],q['dz'],q['view']].append(q)
    for (part,mode,cm,dz,view),pool in groups_.items():
        use=[t for t in pool if t['offered']]
        ctr=Counter((q['r5'],q['r6']) for q in use)
        a=sum(q['r5']=='hit' for q in use);b=sum(q['r6']=='hit' for q in use)
        oldwrong=sum(q['r5']=='wrong' for q in use);wrong=sum(q['r6']=='wrong' for q in use)
        same=[q for q in use if q['r5'] in ('hit','wrong') and q['r6'] in ('hit','wrong')]
        yield dict(part=part,mode=mode,cm=cm,dz=dz,view=view,total=len(pool),selected=len(use),r5_hits=a,r6_hits=b,r5_wrong=oldwrong,r6_wrong=wrong,
            both=ctr['hit','hit'],gained=b-ctr['hit','hit'],lost=a-ctr['hit','hit'],delta=b-a,delta_pp=pct(b-a,len(use)),
            wrong_to_hit=ctr['wrong','hit'],wrong_to_reject=ctr['wrong','rejected'],wrong_to_wrong=ctr['wrong','wrong'],
            r5_reject_to_hit=ctr['rejected','hit'],r5_hit_to_wrong=ctr['hit','wrong'],paired_accepted=len(same),
            paired_p90_5=quant([q['error5'] for q in same],.90),paired_p90_6=quant([q['error6'] for q in same],.90),
            meets=(wrong==0 and b>=a))
def bootstrap(pairs):
    for part in sorted({q['part'] for q in pairs}):
        for dz in [2,5]:
            for view in ['all','bim','gs']:
                runs=defaultdict(lambda:defaultdict(list))
                for q in pairs:
                    if q['part']==part and q['mode']=='main' and q['dz']==dz and view in (q['source'],'all'):
                        runs[q['h_ref'],q['r_ref']][q['id']].append([int(q['r6']=='hit')-int(q['r5']=='hit'),int(q['offered'])])
                assert len(runs)==36 and {len(c) for c in runs.values()}=={6}
                data=np.array([[np.sum(g,axis=0) for g in group.values()] for group in runs.values()])
                idx=np.random.default_rng(620133).integers(0,6,(5000,36,6))
                sampled=data[np.arange(36)[None,:,None],idx].sum((1,2))
                pp=100.*sampled[:,0]/sampled[:,1]
                low,high=np.percentile(pp,[2.5,97.5])
                diff,n=data.sum((0,1))
                yield dict(part=part,dz=dz,view=view,selected=n,delta=diff,delta_pp=pct(diff,n),resampled_low=low,resampled_high=high)
def ablation(out):
    temp=[]
    for q in out:
        if q['mode'] not in ('main','light','extra') or q['version']!='r6':continue
        if not q['offered']:temp.append(dict(q,version='raw'));continue
        valid='error' in q
        temp.append(dict(q,version='raw',accepted=valid,status=('hit' if q.get('error',999.)<=.50+1.e-9 else 'wrong') if valid else 'rejected'))
    return temp
def readout_error(out):
    for part in sorted({r['part'] for r in out}):
        for dz in [2,5]:
            use=[q for q in out if q['part']==part and q['version']=='r6' and q['mode']=='main' and q['dz']==dz and q['offered']]
            ok=[q for q in use if q['accepted']]
            for bias in [-.25,-.10,-.05,0.,.05,.10,.25]:
                v=[]
                for q in ok:
                    fac=1.+bias/dz
                    v.append(math.hypot(q['ex']*fac-q['truth_x'],q['ey']*fac-q['truth_y']))
                wrong=sum(e>.50+1.e-9 for e in v)
                yield dict(part=part,dz=dz,delta_reading_m=bias,selected=len(use),accepted=len(v),hit=len(v)-wrong,wrong=wrong,
                           p50=quant(v),p90=quant(v,.90),maximum=max(v))
def finish(batch,new,old='dev2'):
    out=[]
    for part,stages in [('old',['main','zero','light','negative']),(new,['main','extra','light','negative'])]:
        for mode in stages:
            methods=['r5','r6'] if part!= 'old' or mode in ('main','zero') else ['r6']
            for ver in methods:
                data=extract(old if part=='old' else batch,part,mode,ver)
                assert len(data)=={'main':1728,'zero':1728,'extra':1152,'light':576,'negative':864}[mode]
                out.extend(data)
        print('joined',part,flush=True)
    valid=[q for q in out if q['mode']!='negative']
    bad=[q for q in out if q['mode']=='negative']
    table(D/'scores.csv',valid)
    table(D/'negative.csv',bad)
    table(D/'negative_summary.csv',groups(list(split(bad)),['part','scenario','version','view']))
    table(D/'summary.csv',summary(valid))
    table(D/'ungated.csv',summary(ablation(valid)))
    table(D/'reading_error.csv',readout_error(valid))
    pairs=pairwise(valid)
    table(D/'paired.csv',pairs)
    table(D/'paired_summary.csv',pairs_summary(pairs))
    table(D/'bootstrap.csv',bootstrap(pairs))
    table(D/'grid.csv',groups([q for q in split(valid) if q['mode']=='main'],['part','dz','version','view','h_ref','r_ref']))
    table(D/'exceptions.csv',[q for q in valid if q['status']!='hit'])
    table(D/'failures5.csv',[q for q in pairs if q['r5']=='wrong'])
    counts=Counter((r['part'],r['mode'],r['cm'],r['version'],r['dz'],r['reason']) for r in out)
    table(D/'reasons.csv',[dict(part=p,mode=m,cm=c,version=v,dz=d,reason=r,count=count) for (p,m,c,v,d,r),count in counts.items()])
    print_tab([q for q in summary(valid) if q['view']=='all'])
if __name__=='__main__':finish(*sys.argv[1:])
