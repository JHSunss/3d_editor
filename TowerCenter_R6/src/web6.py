"""Assemble the self-contained R6 report, with raw replay pictures and numerical profiles."""
from base6 import *
from jobs6 import pair_input
from final6 import locate
from matcher6 import combine
import base64

def numeric(x):
    if x=='':return None
    if x=='True':return True
    if x=='False':return False
    try:return int(x)
    except ValueError:
        try:return float(x)
        except ValueError:return x
def data(k):
    return [{key:numeric(v) for key,v in r.items()} for r in rows(D/(k+'.csv'))]

def as_url(im):
    small=cv.resize(im,(1152,648),interpolation=cv.INTER_AREA)
    ok,bits=cv.imencode('.jpg',small,[cv.IMWRITE_JPEG_QUALITY,90])
    assert ok
    return 'data:image/jpeg;base64,'+base64.b64encode(bits.tobytes()).decode('ascii')
def digest(q):
    fields='status reason error ratio hat_h score gap move_x move_y gradient vote sides n agree kept recovered direct appearance h_error move_error uncertainty ngood frac unc flow_mode distance_term click_term'.split()
    return {key:q[key] for key in fields if q.get(key) is not None}
def select(pairs,part):
    # Include every former error in the main run. The gallery never contributes to scores.
    mk=lambda a,i,d,source='old':(source,a,i,d)
    cases=[]
    def view(t,title):
        if not any(x[0]==t for x in cases):cases.append((t,title))
    view(mk('b','zp138',2),'1.45 米旧错点的复核')
    now=[p for p in pairs if p['part']==part]
    bad=[p for p in now if p['r5']=='wrong' and p['dz']==2]
    choose=lambda p:mk(p['arm'],p['id'],p['dz'],p['part'])
    if bad:view(choose(max(bad,key=lambda x:x['error5'])),'新机位 · R5 主测最大超差')
    view(mk('b','zp106',2),'两组近似尺度 · 拒判')
    view(mk('v','zp065',2),'单边遮挡 · 逐边复核')
    view(mk('v','zp106',2),'3DGS · 旧错点')
    for dz in [2,5]:
        for a in ARMS:
            pool=[p for p in now if p['arm']==a and p['dz']==dz and p['r6'] in ('hit','wrong')]
            if pool:view(choose(max(pool,key=lambda x:x['error6'])),'新机位 · 本组最大已接受偏差')
    for p in sorted(pairs,key=lambda r:-(r['error5'] or 0.)):
        if p['r6']=='wrong':view(choose(p),'R6 超差接受')
        if p['r5']=='wrong':view(choose(p),'R5 超差 · R6 '+dict(hit='纠正',rejected='拒判',wrong='超差')[p['r6']])
    for p in now:
        if p['r6']=='rejected':view(choose(p),'新机位 · 拒判')
    return cases

def scenes(part):
    all_=data('scores')
    scores={(s['part'],s['arm'],s['id'],s['dz'],s['version']):s for s in all_ if s['mode']=='main'}
    targets=select([r for r in data('paired') if r['mode']=='main'],part)
    out=[]
    for (split,a,uid,dz),title in targets:
        first,high=pair_input(split,a,uid,15,dz,'original')
        box=clicks(split,a)[uid]
        r=next(q for q in plan(split) if q['id']==uid)
        both=[scores[split,a,uid,dz,m] for m in ('r5','r6')]
        q=locate(first,high,box,PP,F,dz,True)
        if '_profile' not in q:continue
        assert abs(q['ratio']-both[1]['ratio'])<1.e-7 and q['accepted']==both[1]['accepted'],(a,uid,dz)
        grid,bank,patch,loo=q['_profile']
        ix=np.argsort(grid)
        curve=np.column_stack((grid,combine(bank),bank[2],bank[4]))[ix]
        k=r['h']/(r['h']+dz)
        ref1=np.array([r['gt_u'],r['gt_v']])
        ref2=PP+k*(ref1-PP)-F*.15*np.array(r['dir'])/(r['h']+dz)
        out.append(dict(arm=a,part=split,id=uid,dz=dz,title=title,box=box,truth=[ref1.tolist(),ref2.tolist()],k=k,h=r['h'],r=r['offset'],
            first=as_url(first),upper=as_url(high),old=digest(both[0]),new=digest(both[1]),
            profile=np.round(curve,6).tolist(),sides=np.array(q['_side_scores']).round(4).tolist()))
    return out
def build(part):
    d=ROOT/'report'
    def readfile(name):return (d/name).read_text(encoding='utf8')
    obj={k:data(k) for k in ['summary','negative_summary','paired_summary','bootstrap','ungated','line_summary','reading_error','grid']}
    obj.update(title=TITLES,part=part,principal=PP.tolist(),f=F,cases=scenes(part))
    obj['mispicks']=[q for q in data('failures5') if q['mode']=='main']
    html=readfile('layout.html').replace('@@CSS@@',readfile('style.css')).replace('@@JS@@',readfile('dashboard.js')+'\n'+readfile('frames.js'))
    html=html.replace('@@DATA@@',json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    assert '@@' not in html
    (ROOT/'index.html').write_text(html,encoding='utf-8')
    print('embedded gallery',len(obj['cases']),'bytes',len(html.encode('utf8')))
if __name__=='__main__':build(sys.argv[1] if len(sys.argv)>1 else 'test')
