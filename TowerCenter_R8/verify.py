"""Portable independent evidence audit for R8. Uses only Python 3.11 standard library.
Do not rely solely on stored boolean flags. Reproject vertices, recompute tolerances,
rebuild ordered click statistics and compare the two versions' denominators.
"""
from pathlib import Path
from collections import defaultdict, Counter
import math,csv,gzip,hashlib,json,itertools,statistics,sys,os
R=Path(__file__).resolve().parent
A=R/'design';D=R/'results';E=R/'evidence'
def ck(flag,*context):
    if not flag:raise ValueError(context)
def same(x,y,tol=2.e-6):
    if x is None or x=='':return y is None or y==''
    if y is None or y=='':return False
    return math.isclose(float(x),float(y),abs_tol=tol,rel_tol=1.e-8)
def obj(p):return json.loads(p.read_bytes())
def csvrows(p):
    with p.open(encoding='utf-8-sig',newline='')as f:yield from csv.DictReader(f)
def table(k):return csvrows(D/(k+'.csv'))
def digest(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def locked():
    for name in ['capture','native_protocol','policy8','policy8b','nearby','extended','preview']:
        path=A/(name+'.json')
        if not path.exists()and name in ('extended','preview')and '--draft'in sys.argv:continue
        for fn,h in obj(path)['sources'].items():
            p=(R/fn).resolve()
            ck(p.is_relative_to(R) and digest(p)==h,'policy hash',name,fn)
    frozen={k:h for h,k in (s.split('  ',1)for s in (A/'R7_MANIFEST.txt').read_text(encoding='utf-8').splitlines())}
    for p in (R/'src/baseline').rglob('*.py'):
        ck(frozen['src/'+p.relative_to(R/'src/baseline').as_posix()]==digest(p),'R7 core',p.name)
    for r in csvrows(E/'origins.csv'):
        if r['copy']:ck(digest(E/r['copy'])==r['sha256'],'historical evidence',r['copy'])
    poses=set()
    for fn,n in [('main',216),('repeat8',216),('border',72),('turn',72),('blank',36)]:
        rows=obj(A/(fn+'.json'))['poses']
        angles={q['yaw']for q in rows}
        ck(len(angles)==len(rows)==n and poses.isdisjoint(angles),'pose reuse',fn);poses.update(angles)
        if fn in ['main','repeat8']:
            by=Counter((r['h_ref'],r['r_ref']) for r in rows)
            ck(len(by)==36 and set(by.values())=={6},fn,'grid')
    ck(len({q['seed']for q in obj(A/'layouts.json')})==120,'layout seeds')
    print('Frozen algorithms, source tables, distinct poses and 120 layout seeds OK',flush=True)
G=obj(A/'geometry.json');W,H,f,u,v=G['camera']
EX=obj(A/'transfer.json')['models']
def get_vertices(a):
    if a in ['b','v','t','f']:return G['models']['f' if a=='f' else 'b']['relative_vertices']
    return EX[a]['vertices']
def project(p,m,reverse=False):
    if m is None:return p
    ray=[(p[0]-u)/f,(p[1]-v)/f,1.]
    r=[sum(ray[j]*(m[j][i]if reverse else m[i][j])for j in range(3)) for i in range(3)]
    return [u+f*r[0]/r[2],v+f*r[1]/r[2]]
def visible(x):return -.5<=x[0]<W-.5 and -.5<=x[1]<H-.5
def orient(r):
    yaw=math.radians(r['yaw']);cs=math.cos(yaw);sn=math.sin(yaw)
    x,y=r['xy'];origin=[-x*cs-y*sn,-x*sn+y*cs]
    ck(math.dist(origin,r['truth'])<1.e-6,'ground truth',r['case'],r['arm'],r['id'])
    vs=get_vertices(r['arm']) if r['n'] else []
    ck(r['n']==len(vs),'vertex count')
    projected=[]
    for j in [0,1]:
        depth=r['h']+j*r['dz']
        def cam(X,Y):
            return [u+f*((X-x)*cs+(Y-y)*sn-j*r['actual'][0])/depth,v+f*((X-x)*sn-(Y-y)*cs-j*r['actual'][1])/depth]
        rotation=r.get('residual',[None,None])[j]
        target=[cam(*p) for p in vs]
        valid=bool(vs)and visible(project(cam(0.,0.),rotation))and sum(visible(project(p,rotation))for p in target)>=len(vs)-1
        projected.append((target,rotation,valid,depth))
    return origin,projected
def check_cards(r):
    origin,proj=orient(r)
    cards=r['cards'];nr=len(r['menus']['r7'])
    ck(r['menus']['r7']==list(range(1,nr+1))and nr<=5,'original list')
    for version in ['r8','r8b','review']:
        if version not in r['menus']:continue
        m=r['menus'][version]
        ck(len(m)==len(set(m)) and len(m)<=4,'size')
        ck(all(1<=i<=len(cards) and cards[i-1]['accepted']for i in m),'display rejected')
    for i,record in enumerate(cards,1):
        b=record['box'];n=b['n'];m=record['measurement']
        ck(b['rank']==i and b['source']in (0,r['dz']) and n in [3,4],'card ID')
        target,rot,ok,depth=proj[int(bool(b['source']))]
        match=n==r['n'];rms=None
        if match:
            theta=b['theta']-math.pi/2.-math.pi/n
            radius=b['side']/(2*math.sin(math.pi/n))
            corners=[project([b['u']+radius*math.cos(theta+j*2*math.pi/n),b['v']+radius*math.sin(theta+j*2*math.pi/n)],rot,True) for j in range(n)]
            rms=depth/f*math.sqrt(min(sum(math.dist(a,b)**2 for a,b in zip(corners,trial))for trial in itertools.permutations(target))/n)
        ck(same(rms,record['corner_rms']) and record['correct_type']==match,'polygon distance')
        ck(record['visible']==ok and record['eligible']==bool(match and ok and rms<=.20),'eligibility')
        if 'ex'in m and r['n']:
            err=math.dist(origin,[m['ex'],m['ey']])
            ck(same(err,record['error_m']),'position error')
        if record['accepted']:
            ratio=m['ratio'];height=r['dz']*ratio/(1-ratio)
            point=[m['lift_u'],m['lift_v']] if b['source']else [b['u'],b['v']]
            ck(same(height,m['hat_h']) and same(m['ex'],(point[0]-u)*height/f)and same(m['ey'],(point[1]-v)*height/f),'ray and distance',r['case'],r['arm'],r['id'],i)
            status=('hit' if record['error_m']<=.500000001 else 'wrong') if r['n'] else 'unsupported'
        else:status='rejected'
        ck(record['status']==status,'different status',r['id'])
def sentence(r,version):
    boxes=[r['cards'][k-1]for k in r['menus'][version]]
    good=[x for x in boxes if x['eligible']]
    done=[x for x in boxes if x['accepted']]
    bad=[x for x in done if x['status']=='wrong']
    other=[x for x in done if not x['correct_type']]
    if r['n']:status=good[0]['status'] if good else ('missing' if r['active']else 'alignment')
    else:status='unsupported' if done else 'clear'
    err=good[0]['error_m']if good and good[0]['accepted']else None
    return status,err,dict(total=1,hit=int(status=='hit'),wrong=int(status=='wrong'),eligible=int(bool(good)),offered=int(bool(boxes)),missing=int(status=='missing'),
      rejected=int(status=='rejected'),align_fail=int(status=='alignment'),accepted=int(err is not None),shown=len(boxes),returned=len(done),
      unsafe=int(bool(bad)),exposed=int(bool(bad)),bad_slots=len(bad),type_risk=int(bool(other)),risk_union=int(bool(other or bad)),
      safe_hit=int(status=='hit' and not (bad or other)),all_eligible=int(bool(boxes)and len(boxes)==len(good)==len(done)and not bad),
      first_eligible=int(bool(boxes)and boxes[0]['eligible']),first_wrong=int(bool(boxes)and boxes[0]['status']=='wrong'),
      unsupported=int(status=='unsupported'),any_output=int(bool(done)))
def percentile(z,p):
    if not z:return None
    k=(len(z)-1)*p;i=math.floor(k)
    return z[i]+(k-i)*(z[min(i+1,len(z)-1)]-z[i])
def load_jsonl(name):
    with gzip.open(D/(name+'.jsonl.gz'),'rt',encoding='utf8')as f:
        for ln in f:yield json.loads(ln)
def verify_records(name):
    stats=defaultdict(Counter);errs=defaultdict(list);maxima=defaultdict(list)
    trials='trials'if name=='cases'else name+'_trials'
    totals='summary'if name=='cases'else name+'_summary'
    scored={(s['case'],s['arm'],s['id'],s['policy']):[s['status'],s['error_m'],s['unsafe']=='True',int(s['n_shown'])]for s in table(trials)}
    checked=set();units=Counter();buttons=0
    for r in load_jsonl(name):
        a=r['arm'];i=r['id'];case=r['case'];triple=(case,a,i)
        ck(triple not in checked,'duplicate',triple)
        checked.add(triple);units[case]+=1
        check_cards(r);buttons+=len(r['cards'])
        for policy in r['menus']:
            status,error,bins=sentence(r,policy)
            pk=(case,a,i,policy)
            if pk in scored:
                s,e,unsafe,num=scored.pop(pk)
                ck(s==status and same(e,error) and unsafe==bool(bins['unsafe'])and num==bins['shown'],'trial',pk,s,status,e,error)
            if name in ('cases','preview'):
                names=[('all'if r['n'] else 'absent' if case=='blank'else 'pole',0),(r['family'],0),(a,0)]
            else:names=[('all',0),(a,0),('all',r['step']),(a,r['step'])]
            accepted=[r['cards'][j-1]for j in r['menus'][policy]if r['cards'][j-1]['accepted']]
            for g,step in set(names):
                k=(case,policy,g,step)
                stats[k].update(bins)
                if error is not None:errs[k].append(error)
                if r['n']and accepted:maxima[k].append(max(c['error_m']for c in accepted))
    ck(not scored,'unmatched trials',len(scored))
    if name=='cases':
        exp={'main':864,'z5':864,'drift':864,'border':288,'blank':144,'transfer':720,'repeat8':864,
             'same':288,'reverse':288,'datum':288,'relative':288,'stable':288,'world':288,'sitesame':240,'sitereverse':240}
    elif name=='preview':exp={'source':144,'jpeg1080':144,'jpeg720':144,'jpeg540':144}
    elif name=='nearby':exp={'nearby':288}
    else:exp={'ordinary2':432,'local2':288}
    ck(units==exp,'wrong case count',units)
    for row in table(totals):
        key=(row.get('case','nearby'),row['policy'],row.get('group',row.get('arm')),int(row.get('step',0)))
        c=stats[key];es=sorted(errs[key])
        ck(c['total']>0,'empty total',key)
        for item,value in c.items():
            if item=='unsafe':continue
            ck(same(row[item],value),'aggregate',key,item,value,row[item])
        for field,target in dict(average=c['shown']/c['total'],p50=percentile(es,.5),p90=percentile(es,.9),maximum=max(es,default=None),worst_button=max(maxima[key],default=None)).items():
            ck(same(row[field],target),'statistic',key,field,target,row[field])
    print(name,len(checked),'pairs across recorded conditions,',buttons,'measured contours. Geometry, choices and aggregates OK.',flush=True)
def replay():
    seen=defaultdict(list)
    for row in table('replay_r3_r6'):
        arm=row['arm'];version='r'+row['version']
        if row['accepted']=='True':
            if version in ('r3','r4'):
                err=math.hypot(float(row['u'])-float(row['gt_u']),float(row['v'])-float(row['gt_v']))*float(row['h'])/f
            else:err=math.hypot(float(row['ex'])-float(row['truth_x']),float(row['ey'])-float(row['truth_y']))
            ck(same(err,row['error_m'])and ((err<=.500000001)==(row['status']=='hit')),'historical accuracy',arm,version)
        seen[arm,version].append(row)
    for row in table('trials'):
        if row['case']=='main' and row['policy']in ('r7','r8','r8b'):seen[row['arm'],row['policy']].append(row)
    ck(len(seen)==28 and all(len(x)==216 for x in seen.values()),'replay cells')
    for row in table('shared_replay'):
        g=row['group'];k=row['version']
        sub=[x for a in 'bfvt'if g in ('all',a,'BIM'if a in 'bf'else '3DGS')for x in seen[a,k]]
        vals=sorted(float(x['error_m'])for x in sub if x['accepted']=='True')
        ck(len(sub)==int(row['n'])and sum(x['status']=='hit'for x in sub)==int(row['hit'])and same(percentile(vals,.9),row['p90']),'replay summary')
    print('Cross-version replay and both accuracy definitions OK.',flush=True)
def verify_hashes(name,folder):
    count=0
    for row in name.read_text(encoding='utf8').splitlines():
        h,s=row.split('  ',1);p=(folder/s).resolve()
        ck(p.is_relative_to(folder)and digest(p)==h,'changed or absent file',s);count+=1
    print(count,'hashes verified for',name.name,flush=True)
def main():
    locked()
    if '--files'in sys.argv:verify_hashes(R/'SHA256SUMS.txt',R);return
    if '--data'not in sys.argv:verify_hashes(R/'SHA256SUMS.txt',R)
    if '--full'in sys.argv:verify_hashes(A/'image_hashes.txt',R)
    for name in ['cases','nearby','extended','preview']:
        if name in ('extended','preview')and '--draft'in sys.argv:continue
        verify_records(name)
    replay()
    import sys as _sys
    _sys.path.insert(0,str(R/'src'))
    from history8 import confirm
    confirm()
if __name__=='__main__':main()
