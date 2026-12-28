"""Separate input-quality diagnostic on a predetermined subsample, never a phone benchmark."""
from base8 import *
from fresh8 import observed_base,aligned_pair
from review8 import stage,scoring,dest
from consensus8 import revise
from tables8 import one,summary
from lockb8 import locked_b
import gzip
PLAN=A/'preview.json'
def plan():
    locked_b()
    if PLAN.exists():return check(PLAN)
    assert not (C/'preview_data').exists()
    g=np.random.default_rng(80275210)
    ids=[poses8('repeat8')[6*j+int(g.integers(0,6))]['id']for j in range(36)]
    save(PLAN,dict(utc=utc(),sources=codehash([A/'policy8b.json',Path(__file__).resolve()]),ids=ids,seed=80275210,quality=80,
        sizes={'jpeg1080':1080,'jpeg720':720,'jpeg540':540},
        aim='Post-hoc diagnostic on the second cohort. 1 randomly selected pose per cell x four renderings; all thresholds fixed. JPEG 80 on original size vs after area downsampling. Restore the original calibrated pixel grid with bilinear interpolation. Compare to the original JPEGs. Not a mobile-device measurement.'))
def convert(im,h,quality=80):
    size=(16*h//9,h)
    if h!=1080:im=cv.resize(im,size,interpolation=cv.INTER_AREA)
    ok,p=cv.imencode('.jpg',im,[cv.IMWRITE_JPEG_QUALITY,quality])
    if not ok:raise ValueError('encoding error')
    y=cv.imdecode(p,cv.IMREAD_COLOR)
    return cv.resize(y,(W,H),interpolation=cv.INTER_LINEAR) if h!=1080 else y
def run(arms):
    locked_b();cfg=check(PLAN)
    for a in arms:
        start=time.perf_counter();num=0
        for q in poses8('repeat8'):
            i=q['id']
            if i not in cfg['ids']:continue
            original=aligned_pair('repeat8',a,i,2)
            for name,n in cfg['sizes'].items():
                p=C/'preview_data'/name/a/(i+'.json')
                if p.is_file():continue
                views=[convert(im,n,cfg['quality'])for im in original]
                z=observed_base(views,2)
                cards,s,mm=stage(z,lambda:views,2)
                r,repair=revise(s);mm['r8b']=[x['rank'] for x in r]
                t=scoring('main',a,q,verts(a),'BIM' if a in 'bf' else '3DGS',(cards,s,mm))
                t.update(case=name,consensus=repair)
                save(p,t);num+=1
                if num==1 or num%18==0:print('diagnostic',a,num,round(time.perf_counter()-start,1),flush=True)
        print('done',a,num,round(time.perf_counter()-start,1))
def collect():
    cfg=check(PLAN);allrows=[];totals=[]
    with gzip.open(D/'preview.jsonl.gz','wt',encoding='utf8')as f:
        for c in ['source',*cfg['sizes']]:
            rr=[]
            for a in ARMS:
                for i in cfg['ids']:
                    p=dest('repeat8',a,i)if c=='source'else C/'preview_data'/c/a/(i+'.json')
                    rec=read(p);rec['case']=c
                    if c=='source':rec['source_case']='repeat8'
                    rr.append(rec)
                    f.write(json.dumps(rec,separators=(',',':'))+'\n')
            assert len(rr)==144
            for v in ('r7','r8b'):
                sub=[one(r,v)for r in rr];allrows+=sub
                for group in ('all','BIM','3DGS',*ARMS):
                    vls=[r for r in sub if group in ('all',r['arm'],r['family'])]
                    m=summary(vls);totals.append(dict(case=c,group=group,policy=v,**m))
                    if group=='all':print(c,v,m['hit'],m['wrong'],m['exposed'],m['first_eligible'],round(m['p90']*100,2),flush=True)
    table(D/'preview_trials.csv',allrows);table(D/'preview_summary.csv',totals)
if __name__=='__main__':
    if sys.argv[1]=='plan':plan()
    elif sys.argv[1]=='collect':collect()
    else:run(sys.argv[1])
