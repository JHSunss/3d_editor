"""Independent R6 release verifier. Python 3.11 standard library, no camera or network."""
from pathlib import Path
import sys,hashlib,json,csv,math,collections,itertools,functools
R=Path(__file__).resolve().parent
def obj(name):return json.loads((R/name).read_bytes())
def lines(name):
    with (R/name).open('r',encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def table(name):return lines('results/'+name+'.csv')
def insist(ok,*why):
    if not ok:raise ValueError(why)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def close(a,b):return math.isclose(float(a),float(b),abs_tol=.000002,rel_tol=1.e-8)
def fl(r,k):return float(r[k])
def yes(x):return x=='True'
def percentile(e,f):
    a=sorted(e);idx=(len(a)-1)*f;k=int(idx)
    return a[k]+(a[min(len(a)-1,k+1)]-a[k])*(idx-k)
def verify_spec():
    release=obj('design/release.json');part=release['new']
    locked=obj('design/lock_'+release['batch']+'.json')
    insist(locked['parts']==['old',part],'wrong partition')
    for k,v in locked['hash'].items():insist(sha(R/k)==v,'algorithm changed',k)
    config=obj('design/geometry.json')
    w,h,f,u,v=config['camera']
    sets={};clicks={}
    for split in ('old',part):
        records=obj('design/'+split+'.json')['poses']
        gt={q['id']:q for q in records};sets[split]=gt
        bins=collections.Counter((q['h_ref'],q['r_ref']) for q in records)
        insist(len(gt)==216 and len(bins)==36 and set(bins.values())=={6},'grid',split)
        extra=obj('design/'+split+'_aux.json')
        stats=collections.Counter((gt[i]['h_ref'],gt[i]['r_ref']) for i in extra)
        insist(len(stats)==36 and set(stats.values())=={2} and collections.Counter(extra.values())=={-1:36,1:36},'subset',split)
        for rec in records:
            insist(close(math.hypot(*rec['dir']),1.) and close(math.hypot(rec['dx'],rec['dy']),rec['offset']),'translation',split,rec['id'])
            if split!= 'old':insist(rec['levels']==([15,5,30] if rec['id'] in extra else [15]),'drift samples')
        for a in 'bfvt':
            name=split+'_clicks_'+a
            selected=obj('design/'+name+'.json')
            menus=obj('design/'+split+'_menu_'+a+'.json')
            clicks[split,a]=selected
            insist(menus.keys()==gt.keys() and selected.keys()<=gt.keys(),'menu',split,a)
            vertices=config['models']['f' if a=='f' else 'b']['relative_vertices']
            for i,rec in gt.items():
                t=math.radians(rec['yaw']);cs=math.cos(t);sn=math.sin(t)
                def proj(px,py):
                    x=px-rec['dx'];y=py-rec['dy']
                    return u+f*(x*cs+y*sn)/rec['h'],v+f*(x*sn-y*cs)/rec['h']
                insist(math.dist(proj(0,0),(rec['gt_u'],rec['gt_v']))<1e-6,'camera',split,a,i)
                target=[proj(x,y) for x,y in vertices]
                visible=sum(-.5<=x<w-.5 and -.5<=y<h-.5 for x,y in target)
                picked=None;insist(len(menus[i])<=5,'too many proposals')
                for j,b in enumerate(menus[i],1):
                    insist(b['rank']==j,'candidate order',a,i,j)
                    n=b['n']
                    if n!=len(target) or visible<n-1 or not rec['in_frame']:continue
                    s=b['side']/(2*math.sin(math.pi/n))
                    angles=[b['theta']-math.pi*.5-math.pi/n+2*k*math.pi/n for k in range(n)]
                    p=[(b['u']+s*math.cos(t),b['v']+s*math.sin(t)) for t in angles]
                    dev=min(math.sqrt(sum(math.dist(x,y)**2 for x,y in zip(p,g))/n) for g in itertools.permutations(target))*rec['h']/f
                    if dev<=.2:picked=b;break
                insist((i in selected)==(picked is not None),'oracle selection',split,a,i)
                if picked:
                    for key in ('u','v','n','side','theta','rank','index'):insist(picked[key]==selected[i][key],'edited click',i,a,key)
    insist({r['yaw'] for r in sets[part].values()}.isdisjoint(r['yaw'] for r in sets['old'].values()),'non-independent poses')
    print('Matched pose sets, geometry, eligible first clicks and frozen code OK',flush=True)
    return part,sets,clicks,config['camera']

def check_r6(q):
    if not q.get('ratio'):return 'no_motion',False
    x=lambda k:float(q[k])
    if x('ngood')<50 or x('frac')<.28 or x('spread')<.08 or x('unc')>3:return 'flow',False
    if x('tone_mad')>15:return 'exposure',False
    if not .115<x('ratio')<.965 or x('uncertainty')>.075:return 'geometry',False
    if x('score')<.32 or x('vote')<.33 or x('sides')<2:return 'evidence',False
    if x('gap')<.03:return 'rival',False
    if x('agree')<3 or x('kept')<x('n')-1:
        restore=x('agree')>=5 and x('gap')>=.10 and x('sides')>=x('n')-1 and x('gradient')>=.16 and x('direct')>=x('n')-1
        return ('accepted',True) if restore else ('stability',False)
    if x('sides')<x('n')-1:return 'coverage',False
    if x('gradient')<.16:return 'edges',False
    return 'accepted',False
def aggregates(inp,aggregated,columns):
    groups=collections.defaultdict(list)
    for r in inp:
        for group in ('all',r['arm'],r['source']):
            groups[tuple(r[c] for c in columns)+(group,)].append(r)
    for q in aggregated:
        tag=tuple(q[c] for c in columns)+(q['view'],)
        g=groups.pop(tag);use=[r for r in g if yes(r['offered'])];ok=[r for r in use if yes(r['accepted'])]
        e=[fl(r,'error') for r in ok if r.get('error')]
        counts=collections.Counter(r['status'] for r in g)
        nums=dict(total=len(g),selected=len(use),accepted=len(ok),hit=counts['hit'],wrong=counts['wrong'],invalid_accept=counts['invalid_accept'],
             rejected=len(use)-len(ok),miss=len(g)-len(use),hit10=sum(x<=.1 for x in e),hit25=sum(x<=.25 for x in e))
        if use:nums['rate']=100*counts['hit']/len(use)
        nums['overall']=100*counts['hit']/len(g)
        if e:nums.update(p50=percentile(e,.5),p90=percentile(e,.9),p95=percentile(e,.95),maximum=max(e))
        for item in ('h_error','k_error','move_error'):
            pool=[fl(r,item) for r in (use if item=='move_error' else ok) if r.get(item)]
            if pool:nums[item+'_p50']=percentile(pool,.5);nums[item+'_p90']=percentile(pool,.9)
        for k,w in nums.items():insist(close(q[k],w),'summary',tag,k,w,q[k])
    insist(not groups,'missing groups',list(groups)[:4])

def audit():
    part,sets,clicks,cam=verify_spec()
    w,h,f,u,v=cam
    scores=table('scores');invalid=table('negative');oneband=table('line')
    archive={(q['arm'],q['id'],q['cm'],q['dz']):q for q in table('archive')}
    keys=set()
    n=collections.Counter()
    for q in itertools.chain(scores,invalid,oneband):
        split,a,i,m,version=q['part'],q['arm'],q['id'],q['mode'],q['version']
        z,cm=int(q['dz']),int(q['cm'])
        tag=split,a,i,m,cm,z,q['scenario'],version
        insist(tag not in keys,'duplicate',tag);keys.add(tag)
        n[split,m,version]+=1
        r=sets[split][i];box=clicks[split,a].get(i)
        insist((box is not None)==yes(q['offered']),'paired click',tag)
        insist(q['source']==('bim' if a in 'bf' else 'gs'),'source',tag)
        insist(z in [2,5] and (m!='negative' or z==2),'baseline',tag)
        if m=='main':insist(cm==15,'main motion',tag)
        if m=='extra':insist(cm in [5,30] and cm in r['levels'],'stress motion',tag)
        if m=='zero':insist(cm==0,'still',tag)
        if not box:
            insist(q['status']=='no_selection' and not yes(q['accepted']),'missing',tag);continue
        insist(close(box['u'],q['click_u']) and close(box['v'],q['click_v']),'modified click',tag)
        returned=yes(q['accepted'])
        if version=='r6':
            reason,rec=check_r6(q)
            insist(q['reason']==reason and (reason=='accepted')==returned and yes(q['recovered'])==rec,'release gate',tag)
        if version=='r5':
            raw=archive[a,i,str(cm),str(z)] if split=='old' else q
            ref=.11<fl(raw,'ratio')<.96 and fl(raw,'relative_shift')<.31 and fl(raw,'fraction')>=.4 and fl(raw,'score')>=.33 and fl(raw,'fine')>=.30 and fl(raw,'gap')>=.035
            insist(ref==returned and close(q['ratio'],raw['ratio']),'R5 gate',tag)
        if m=='negative':
            insist(q['status']==('invalid_accept' if returned else 'rejected'),'invalid input',tag);continue
        if not q.get('ratio'):
            insist(not returned and q['status']=='rejected','without match',tag);continue
        k=fl(q,'ratio');est=z*k/max(1.e-6,1-k);hh=r['h']
        expected=[(r['gt_u']-u)*hh/f,(r['gt_v']-v)*hh/f]
        pred=[(box['u']-u)*est/f,(box['v']-v)*est/f]
        er=math.dist(expected,pred)
        for key,value in dict(truth_x=expected[0],truth_y=expected[1],ex=pred[0],ey=pred[1],hat_h=est,h_error=abs(est-hh),error=er,
           move_error=math.dist([fl(q,'move_x'),fl(q,'move_y')],[t*cm/100 for t in r['dir']]),k_error=abs(k-hh/(hh+z))).items():
            insist(close(q[key],value),'measurement',tag,key,q[key],value)
        if version=='r6':
            insist(close((u-fl(q,'fx0'))*z/f,q['move_x']) and close((v-fl(q,'fy0'))*z/f,q['move_y']),'global motion',tag)
        correct='rejected' if not returned else ('hit' if er<=.50+1e-9 else 'wrong')
        insist(q['status']==correct,'wrong label',tag)
    for dataset in ('old',part):
        for mode,size in [('main',1728),('extra' if dataset==part else 'zero',1152 if dataset==part else 1728),('light',576),('negative',864)]:
            versions=['r6'] if dataset=='old' and mode in ('light','negative') else ['r5','r6']
            for model in versions:insist(n[dataset,mode,model]==size,'sample size',dataset,mode,model)
        insist(n[dataset,'main','line']==1728,'one-band set')
    fields=['part','mode','cm','dz','version']
    aggregates(scores,table('summary'),fields)
    aggregates(invalid,table('negative_summary'),['part','scenario','version'])
    aggregates(oneband,table('line_summary'),fields)
    aggregates([q for q in scores if q['mode']=='main'],table('grid'),['part','dz','version','h_ref','r_ref'])
    pre=[]
    for q in scores:
        if q['mode']=='zero' or q['version']!='r6':continue
        r=dict(q,version='raw')
        if r.get('error'):r.update(accepted='True',status='hit' if fl(r,'error')<=.50+1e-9 else 'wrong')
        pre.append(r)
    aggregates(pre,table('ungated'),fields)
    paired=table('paired')
    join={(r['part'],r['mode'],r['arm'],r['id'],r['cm'],r['dz'],r['version']):r for r in scores}
    for t in paired:
        tag=tuple(t[k] for k in ['part','mode','arm','id','cm','dz'])
        for ver in ('r5','r6'):insist(t[ver]==join[tag+(ver,)]['status'],'bad pair',tag,ver)
    for r in table('paired_summary'):
        sub=[t for t in paired if all(t[k]==r[k] for k in ['part','mode','cm','dz']) and r['view'] in ('all',t['arm'],t['source']) and yes(t['offered'])]
        cc=collections.Counter((t['r5'],t['r6']) for t in sub)
        got=sum(t['r6']=='hit' for t in sub);prior=sum(t['r5']=='hit' for t in sub);wrong=sum(t['r6']=='wrong' for t in sub)
        nums=dict(both=cc['hit','hit'],gained=got-cc['hit','hit'],lost=prior-cc['hit','hit'],delta=got-prior,wrong_to_hit=cc['wrong','hit'],wrong_to_reject=cc['wrong','rejected'],r5_hits=prior,r6_hits=got,r6_wrong=wrong)
        insist(safe_meets(r)==(wrong==0 and got>=prior),'criterion')
        for k,val in nums.items():insist(int(r[k])==val,'paired summary',k)
    print('Decisions, displacements, paired denominators and quantiles OK',len(scores),len(invalid),len(oneband),flush=True)
    return part
def safe_meets(r):return yes(r['meets'])
def full(part):
    for m in ['old',part]:
        for q in lines('design/'+m+'_renders.csv'):
            p=(R.parent/q['relative']).resolve()
            insist(p.is_relative_to(R.parent) and sha(p)==q['sha256'],'image hash',p)
    print('Local source images OK')
def digest():
    fs=(R/'SHA256SUMS.txt').read_text(encoding='utf8').splitlines()
    for line in fs:
        s,n=line.split('  ',1);p=(R/n).resolve()
        insist(p.is_relative_to(R) and sha(p)==s,'file changed',n)
    print('Release hashes OK',len(fs))
if __name__=='__main__':
    part=audit()
    if '--full' in sys.argv:full(part)
    if '--data' not in sys.argv:digest()
