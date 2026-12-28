"""Transparent denominators throughout the R8 study. Only reads finished observations."""
from base8 import *
from review8 import NOMINAL,TILT,TRANSFER,source,dest,locked
from ground8 import qualify
import gzip,statistics
ALL=NOMINAL+TILT+TRANSFER
ORDERS=['r7','r8','retain','basic','pool','foreground','plane','preview']
def fraction(p,n):return 100.*p/n if n else None
def records(case):
    for a,q,v,family in source(case):
        p=dest(case,a,q['id'])
        z=read(p)
        assert z['arm']==a and z['case']==case and z['id']==q['id'] and z['n']==len(v)
        yield z
def stamp(r):
    return dict(case=r['case'],arm=r['arm'],id=r['id'],family=r['family'],target_n=r['n'],dz=r['dz'],
                h_ref=r['h_ref'],r_ref=r['r_ref'],h=r['h'],r=r['r'],truth_x=r['truth'][0],truth_y=r['truth'][1],
                dx=r['actual'][0],dy=r['actual'][1])
def choices(r,ver):
    return [r['cards'][k-1] for k in r['menus'][ver]]
def one(r,ver,criterion='eligible'):
    group=choices(r,ver);known=r['n']>0
    eligible=[c for c in group if qualify(c,criterion)]
    selected=eligible[0] if eligible else None
    acc=[c for c in group if c['accepted']]
    mis=[c for c in acc if c['status']=='wrong']
    diff=[c for c in acc if not c['correct_type']]
    anybad=bool(mis or diff)
    status=selected['status'] if selected else ('missing'if r['active']else 'alignment')
    if not known:status='unsupported' if acc else 'clear'
    false=self_wrong=0
    if group:
        h=group[0];false=int(h['status']=='wrong')
        self_wrong=int(h['accepted']and not h['correct_type'])
    result=dict(**stamp(r),policy=ver,n_shown=len(group),n_returned=len(acc),eligible=len(eligible),choice=group.index(selected)+1 if selected else 0,
              raw_rank=selected['box']['rank'] if selected else 0,origin=selected['box']['source'] if selected else None,
              status=status,accepted=bool(selected and selected['accepted']),error_m=selected['error_m']if selected and selected['accepted']else None,
              reason=selected['reason']if selected else ('alignment'if not r['active']else 'none_shown'if not group else 'no_eligible'),
              unsafe=bool(mis),unsafe_type=bool(diff),bad_slots=len(mis),type_slots=len(diff),max_error=max((c['error_m']for c in acc),default=None) if known else None,
              safe_hit=status=='hit'and not anybad,all_eligible=bool(group)and len(eligible)==len(group) and len(acc)==len(group) and not anybad,
              any_hit=any(c['status']=='hit'for c in eligible),all_valid_hit=bool(eligible)and all(c['status']=='hit'for c in eligible),
              first_eligible=bool(group)and qualify(group[0],criterion),first_wrong=false,first_identity=self_wrong,
              first_hit=bool(group and group[0]['status']=='hit'and group[0]['correct_type']),
              first_error=group[0]['error_m'] if group and group[0]['accepted']else None,
              unanimous=bool(group and len(acc)==len(group)and not anybad),
              eligible_share=len(eligible)/len(group) if group else 0.,
              uniform_raw_hit=sum(c['status']=='hit'and c['correct_type']for c in group)/len(group) if group else 0.,
              extra_shown=sum(c['box']['rank']>5 for c in group),extra_tested=max(0,len(r['cards'])-len(r['menus']['r7'])),
              uniform_error=len(mis)/len(group) if group else 0.)
    if result['accepted']:
        m=selected['measurement']
        result.update(ex=m['ex'],ey=m['ey'],move_x=m['move_x'],move_y=m['move_y'],estimated_h=m['hat_h'],
            error_upper=math.hypot(m['ex']-m['move_x']-r['truth'][0]+r['actual'][0],m['ey']-m['move_y']-r['truth'][1]+r['actual'][1]))
    return result
def summary(t):
    n=len(t)
    count=lambda key:sum(int(r[key]) for r in t)
    ctr=Counter(q['status'] for q in t)
    uv=[q['error_m']for q in t if q['accepted']]
    maxes=[q['max_error'] for q in t if q['max_error']is not None]
    sel=sum(q['eligible']>0 for q in t);shown=sum(q['n_shown']>0 for q in t)
    ret=sum(q['n_returned']>0 for q in t);n_bad=sum(q['unsafe']or q['unsafe_type'] for q in t)
    return dict(total=n,offered=shown,empty=n-shown,eligible=sel,missing=ctr['missing'],rejected=ctr['rejected'],align_fail=ctr['alignment'],
             accepted=len(uv),hit=ctr['hit'],wrong=ctr['wrong'],rate=fraction(ctr['hit'],n),conditional=fraction(ctr['hit'],sel),
             p50=quant(uv),p90=quant(uv,.90),p95=quant(uv,.95),maximum=max(uv,default=None),
             p90_upper=quant([q['error_upper']for q in t if q['accepted']],.90),hit10=sum(x<=.1 for x in uv),hit25=sum(x<=.25 for x in uv),
             exposed=count('unsafe'),type_risk=count('unsafe_type'),risk_union=n_bad,
             safe_hit=count('safe_hit'),all_eligible=count('all_eligible'),all_valid_hit=count('all_valid_hit'),
             first_eligible=count('first_eligible'),first_hit=count('first_hit'),first_wrong=count('first_wrong'),first_type=count('first_identity'),
             worst_button=max(maxes,default=None),shown=count('n_shown'),returned=count('n_returned'),bad_slots=count('bad_slots'),
             wrong_type_slots=count('type_slots'),average=count('n_shown')/n,average_nonempty=count('n_shown')/shown if shown else None,
             any_output=ret,unsupported=ctr['unsupported'],extra_shown=count('extra_shown'),extra_tested=count('extra_tested') if t[0]['policy'] in ['r8','retain','pool']else 0,
             selected_extra=sum(q['raw_rank']>5 for q in t),
             any_hit=count('any_hit'),unanimous=count('unanimous'),uniform_error=100*sum(q['uniform_error']for q in t)/n,
             uniform_raw_hit=100*sum(q['uniform_raw_hit']for q in t)/n,
             mean_eligible_share=100*sum(q['eligible_share']for q in t)/n)
def breakdown(ls):
    g=defaultdict(list)
    for x in ls:
        if x['target_n']>0:keys=['all',x['family'],x['arm']]
        elif x['family']=='M1':keys=['pole',x['arm']]
        else:keys=['absent',x['family'],x['arm']]
        for k in dict.fromkeys(keys):g[k].append(x)
    return g
def pairs(left,right):
    assert [(x['arm'],x['id']) for x in left]==[(x['arm'],x['id']) for x in right]
    both=sum(a['status']==b['status']=='hit'for a,b in zip(left,right))
    won=sum(a['status']!='hit'and b['status']=='hit'for a,b in zip(left,right))
    lost=sum(a['status']=='hit'and b['status']!='hit'for a,b in zip(left,right))
    risky_old=sum(q['unsafe']for q in left);risky_new=sum(q['unsafe']for q in right)
    caught=sum(a['unsafe']and not b['unsafe']for a,b in zip(left,right))
    introduced=sum(b['unsafe']and not a['unsafe']for a,b in zip(left,right))
    xy=[(a['error_m'],b['error_m'])for a,b in zip(left,right)if a['status']==b['status']=='hit']
    return dict(total=len(left),old=both+lost,new=both+won,both=both,won=won,lost=lost,net=won-lost,
        delta_pp=fraction(won-lost,len(left)),unsafe7=risky_old,unsafe8=risky_new,removed=caught,added=introduced,
        reduction=fraction(risky_old-risky_new,risky_old),safe7=sum(x['safe_hit']for x in left),safe8=sum(x['safe_hit']for x in right),
        shared_p907=quant([a for a,b in xy],.90),shared_p908=quant([b for a,b in xy],.90))
def tabulate(case,ls):
    trial={v:[one(q,v) for q in ls]for v in ORDERS}
    scores=[];paired=[]
    for policy,items in trial.items():
        by=breakdown(items)
        for group,part in by.items():
            if group.startswith('V8-')and policy not in ['r7','r8']:continue
            if group not in ('all','pole','absent')and policy not in ('r7','r8','retain'):continue
            rec=dict(case=case,group=group,policy=policy,**summary(part))
            scores.append(rec)
            if group in ('all','absent','pole') and policy in ('r7','r8'):
                print(case,group,policy,*(rec[k]for k in ('total','hit','wrong','exposed','type_risk','safe_hit','first_eligible','any_output')),
                     round(rec['p90']*100,2)if rec['p90'] is not None else '-',flush=True)
    by8=breakdown(trial['r8'])
    for k,g in breakdown(trial['r7']).items():
        if g[0]['target_n']>0:paired.append(dict(case=case,group=k,**pairs(g,by8[k])))
    return scores,paired,trial
def packed_rows(obs):
    for r in obs:
        for c in r['cards']:
            b=c['box'];q=stamp(r)
            q.update(rank=b['rank'],origin=b['source'],n=b['n'],method=b['method'],u=b['u'],v=b['v'],side=b['side'],theta=b['theta'])
            q.update(c['measurement']);q.update(c['features'])
            for k in ['eligible','accepted','correct_type','visible','corner_rms','iou','center_m','status','reason','error_m']:q[k]=c[k]
            for k in ['r7','r8','retain','basic','pool']:
                sel=r['menus'][k]
                q['order_'+k]=sel.index(b['rank'])+1 if b['rank']in sel else 0
            yield q
def collect(cases):
    locked()
    for case in cases:
        ls=list(records(case))
        scores,pair,trial=tabulate(case,ls)
        group=C/'totals'/case
        table(group/'summary.csv',scores);table(group/'pair.csv',pair)
        table(group/'trials.csv',(q for p in ['r7','r8','retain','basic']for q in trial[p]))
        table(group/'buttons.csv',packed_rows(ls))
        if case in TILT+TRANSFER:
            out=[]
            for q in ls:
                rec=stamp(q)
                for k,v in q['alignment'].items():
                    if not k.startswith('correction'):rec[k]=v
                if q['active']:rec.update(tilt1=q['residual_angle'][0],tilt2=q['residual_angle'][1],relative=q['shift_angle'])
                out.append(rec)
            table(group/'orientation.csv',out)
        if case in ('main','border','transfer'):
            clicks=[]
            for policy in ('r7','r8'):
                for criterion in ('strict','eligible','loose','overlap'):
                    r=[one(z,policy,criterion)for z in ls if z['n']]
                    clicks.append(dict(case=case,policy=policy,criterion=criterion,**summary(r)))
            table(group/'clicks.csv',clicks)
        with gzip.open(group/'cases.jsonl.gz','wt',encoding='utf8',compresslevel=5) as f:
            for z in ls:f.write(json.dumps(z,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n')
def merge():
    for name in ['summary','pair','trials','buttons','orientation','clicks']:
        files=[C/'totals'/k/(name+'.csv') for k in ALL if (name not in ['orientation','clicks'] or
                name=='orientation'and k in TILT+TRANSFER or name=='clicks'and k in ('main','border','transfer'))]
        table(D/(name+'.csv'),(q for fs in files for q in rows(fs)))
    with (D/'cases.jsonl.gz').open('wb') as out:
        for k in ALL:out.write((C/'totals'/k/'cases.jsonl.gz').read_bytes())
if __name__=='__main__':
    if sys.argv[1:]and sys.argv[1]=='merge':merge()
    else:collect(sys.argv[1:]or ALL)
