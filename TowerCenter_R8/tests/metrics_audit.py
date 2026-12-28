"""Independent audit of matched comparisons, thresholds, scale readouts, timing, examples."""
import csv,math,statistics,itertools,json,sys
from pathlib import Path
from collections import defaultdict,Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from verify import table,ck,same,percentile,load_jsonl,obj,R,A
def verify_secondary():
    truth=defaultdict(list)
    for q in table('trials'):
        for group in set([q['arm'],q['family'],'all'if int(q['target_n']) else 'none']):
            truth[q['case'],group,q['policy']].append((q['id'],q['arm'],q['status']=='hit',q['unsafe']=='True',q['safe_hit']=='True'))
    for z in table('pair'):
        x=truth[z['case'],z['group'],z['left']];y=truth[z['case'],z['group'],z['right']]
        ck(len(x)==len(y)==int(z['total']),'pair count')
        counts=Counter()
        for a,b in zip(x,y):
            ck(a[:2]==b[:2],'pose alignment')
            counts.update(dict(won=b[2]and not a[2],lost=a[2]and not b[2],both=a[2]and b[2],
              old=a[2],new=b[2],removed=a[3]and not b[3],added=b[3]and not a[3],unsafe7=a[3],unsafe8=b[3],
              safe7=a[4],safe8=b[4]))
        for k,v in counts.items():ck(v==int(z[k]),'outcome pair',z['group'],k,v)
    print('Paired wins, losses and changes in risk OK.',flush=True)
    s=defaultdict(list)
    for q in table('trials'):
        if q['accepted']=='True'and q['case']in ['main','repeat8','z5']:s[q['case'],q['policy']].append(q)
    for r in table('altitude'):
        dist=[]
        for q in s[r['case'],r['policy']]:
            coeff=(float(q['dz'])+float(r['bias']))/float(q['dz'])
            dist.append(math.dist([float(q['ex'])*coeff,float(q['ey'])*coeff],[float(q['truth_x']),float(q['truth_y'])]))
        ck(len(dist)==int(r['n'])and same(max(dist),r['worst']) and same(percentile(sorted(dist),.9),r['p90'])
             and sum(d>.500000001 for d in dist)==int(r['wrong']),'readout sensitivity')
    stamps=list(table('timing'))
    for q in stamps:
        ck(same(q['r7'],float(q['shared'])+float(q['match_one']))and same(q['r8b'],float(q['shared'])+float(q['extra_steps'])+float(q['all_first'])),'timing sum')
    for x in table('timing_summary'):
        z=[float(q[x['part']]) for q in stamps]
        ck(same(x['p50'],statistics.median(z)) and same(x['p90'],percentile(sorted(z),.90)),'timing percentiles')
    print('Fixed-match height sensitivity and timing OK.',flush=True)
    tests=defaultdict(list);clicks=defaultdict(list)
    for z in table('length_ablation'):tests[z['case']].append(z)
    for z in table('clicks'):clicks[z['case']].append(z)
    budget=defaultdict(Counter);alt=defaultdict(Counter);seen=set()
    for r in load_jsonl('cases'):
        case=r['case']
        if not r['n']:continue
        for z in tests[case]:
            v=z['version'];limit=z['limit'];items=[r['cards'][k-1]for k in r['menus'][v]]
            n=len(r['menus']['r8b'])if not limit.isdigit()else int(limit)
            cand=[x for x in items if limit!='same_count_accepted'or x['accepted']][:n]
            h=next((x['status']=='hit'for x in cand if x['eligible']),False)
            budget[case,v,limit].update(dict(total=1,hit=h,exposed=any(x['status']=='wrong'for x in cand),options=len(cand)))
        for z in clicks[case]:
            v=z['policy'];rule=z['criterion'];limit={'strict':.15,'eligible':.20,'loose':.25,'overlap':None}[rule]
            status='missing'if r['active']else 'align_fail'
            for j in r['menus'][v]:
                x=r['cards'][j-1]
                if not x['correct_type']or not x['visible']:continue
                if (x['iou']>=.5 if limit is None else x['corner_rms']<=limit):
                    status=x['status'];break
            alt[case,v,rule].update([status,'total'])
    for groups,obs,cols,col in [(tests,budget,('total','hit','exposed','options'),'limit'),(clicks,alt,('total','hit','wrong','missing','rejected','align_fail'),'criterion')]:
        for case,records in groups.items():
            for r in records:
                key=case,r.get('policy',r.get('version')),r[col]
                for k in cols:ck(int(r[k])==obs[key][k],'counterfactual',key,k)
    print('List truncation and four alternate click definitions OK.',flush=True)
    for p in ['main','repeat8','transfer','border']:
        trials=[r for r in table('paired_intervals')if r['case']==p]
        for item in trials:
            high,low=item['comparison'].split('-')
            if item['field']=='n_shown':continue
            j={'hit':2,'unsafe':3,'safe_hit':4}.get(item['field'])
            if j is None:continue
            subset=lambda v:truth[p,'all',v]
            score=lambda v:100*sum(t[j]for t in subset(v))/len(subset(v))
            ck(same(item['delta'],score(high)-score(low)) and float(item['low'])<=float(item['high']),'resampling effect',p)
    print('Resampling point estimates OK.')
    if (R/'results/raw_replay.csv').exists():
        direct={(r['arm'],r['id']):r for r in table('raw_replay')}
        display={(q['arm'],q['id']):q for q in table('trials')if q['case']=='repeat8'and q['policy']=='r8b'}
        ck(len(direct)==864 and direct.keys()==display.keys(),'raw replay set')
        for k,r in direct.items():
            q=display[k]
            ck(int(r['measured'])==5+int(q['extra_tested']) and int(r['shown'])==int(q['n_shown']),'candidate counts',k)
            ck((q['status']=='hit')==bool(int(r['hit'])) and bool(int(r['risky']))==(q['unsafe']=='True'),'raw decisions',k)
            ck(float(r['max_polygon_delta'])<.0002 and float(r['max_position_delta_m'])<.0002,'replay discrepancy',k)
        print('Raw-pixel replay evidence covers all 864 held-out inputs.')
    # Each input degradation must reuse the same observations and preserve labels.
    if (R/'results/preview_trials.csv').exists():
        grouped=defaultdict(list)
        for rec in table('preview_trials'):
            grouped[rec['arm'],rec['id'],rec['policy']].append(rec)
        ref={(r['arm'],r['id'],r['policy']):r for r in table('trials') if r['case']=='repeat8'}
        ck(len(grouped)==288,'image-channel roster')
        for key,units in grouped.items():
            ck({r['case']for r in units}=={'source','jpeg1080','jpeg720','jpeg540'},'condition')
            for r in units:
                ck(all(ref[key][col]==r[col] for col in ['truth_x','truth_y','h','dx','dy']),'changed pose')
                if r['case']=='source':
                    ck(all(ref[key][col]==r[col]for col in ['choice','raw_rank','status','error_m','unsafe']),'base case')
        print('Re-encoding controls agree with the second photo cohort.')
if __name__=='__main__':verify_secondary()
