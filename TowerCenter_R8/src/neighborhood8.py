"""Post-lock local challenge. These are highly related views of two known failures.
Each camera position is genuinely re-rendered. Never pool these with the held-out draw.
"""
from base8 import *
from native8 import mesh_frame,background,ext_import,load_dependencies
from fresh8 import observed_base
from review8 import workflow,stage,scoring
from consensus8 import revise
from lockb8 import locked_b
from tables8 import one,summary
import gzip
PLAN=A/'nearby.json'
def layout():
    d=read(A/'transfer.json')
    a='V8-T4-22'
    return {'f':(poses8('main')[107],verts('f')),a:(d['groups'][a][1],d['models'][a]['vertices'])}
def design():
    locked_b()
    if PLAN.exists():return check(PLAN)
    assert not (C/'localstress').exists()
    g=np.random.default_rng(8722037);groups={}
    for name,(orig,vs) in layout().items():
        assert orig['id'] in ('z8107','u1')
        ls=[]
        for j,(radius,height,yaw,shift) in enumerate([(.025,.04,.5,5.),(.15,.25,4.,25.),(.50,.75,15.,180.)]):
            for k in range(48):
                q=dict(orig)
                angle=g.uniform(-np.pi,np.pi);r=radius*math.sqrt(g.random())
                x=orig['dx']+r*math.cos(angle);y=orig['dy']+r*math.sin(angle)
                z=orig['h']+g.uniform(-height,height)
                deg=orig['yaw']+g.uniform(-yaw,yaw);s=math.sin(math.radians(deg));c=math.cos(math.radians(deg))
                u=U-F*(x*c+y*s)/z;v=V+F*(y*c-x*s)/z
                a0=math.atan2(orig['shift'][1],orig['shift'][0])+math.radians(g.uniform(-shift,shift))
                d=math.hypot(*orig['shift']) if j<2 else g.uniform(.015,.34)
                q.update(dx=x,dy=y,h=z,yaw=deg,offset=math.hypot(x,y),gt_u=u,gt_v=v,
                    shift=[d*math.cos(a0),d*math.sin(a0)],step=j+1,id=f'c{j}_{k:02d}',in_frame=bool(-.5<=u<W-.5 and -.5<=v<H-.5),
                    noise=int(g.integers(1,10**8)),light=orig['light']if j<2 else int(g.integers(4)))
                ls.append(q)
        groups[name]=ls
    save(PLAN,dict(utc=utc(),sources=codehash([A/'policy8b.json',ROOT/'src/neighborhood8.py']),seed=8722037,
       design='Retrospective regression challenge after no A/B disagreement on the fresh second cohort. Two specific problem anchors, not new sites. 48 offsets per step per anchor, fixed appearance in first two steps, last step adds new horizontal displacement length and changes lighting. Randomized sensor noise. Scores are for local stability only.',
       groups=groups))
def run(lane,lanes):
    locked_b();cfg=check(PLAN);sim=load_dependencies()
    from simulator import photometry
    start=time.perf_counter()
    for a,(orig,vs)in layout().items():
        if a=='f':
            e=sim('f');mesh=e.bim;ground=mesh[-1];height=e.steel
        else:
            m=ext_import();mesh=m.mesh(a,orig['coat']);height=mesh[-1];ground=-height
        for j,q in enumerate(cfg['groups'][a]):
            if j%lanes!=lane:continue
            p=C/'localstress'/a/(q['id']+'.json')
            if p.exists():continue
            images=[];bg=background(q)
            for level in [0,2]:
                path=p.parent/q['id']/(str(level)+'.jpg')
                if not path.exists():
                    im=mesh_frame(mesh,height,ground,bg,q,level,np.eye(3))
                    pixel,quality=photometry(im,q,q['noise']+level)
                    put(path,pixel,quality)
                images.append(pic(path))
            z=observed_base(images,2);cards,s,mm=stage(z,lambda:images,2)
            r,repair=revise(s);mm['r8b']=[x['rank']for x in r]
            t=scoring('main',a,q,vs,'BIM'if a=='f' else 'T4',(cards,s,mm))
            t.update(case='nearby',step=q['step'],consensus=repair)
            save(p,t)
            if (j//lanes)%12==0:print('near',a,lane,j,round(time.perf_counter()-start,1),flush=True)
        if a=='f':e.close()
        del mesh
    print('done',lane,round(time.perf_counter()-start,1))
def collect():
    cfg=check(PLAN)
    r=[read(C/'localstress'/a/(q['id']+'.json')) for a,ls in cfg['groups'].items()for q in ls]
    assert len(r)==288
    with gzip.open(D/'nearby.jsonl.gz','wt',encoding='utf-8')as f:
        for z in r:f.write(json.dumps(z,separators=(',',':'))+'\n')
    ls=[];t=[]
    for a in ['all',*cfg['groups']]:
        for step in range(4):
            sub=[w for w in r if a in ('all',w['arm'])and step in (0,w['step'])]
            for v in ['r7','r8','r8b']:
                metrics=[dict(one(q,v),step=q['step'])for q in sub]
                out=dict(arm=a,step=step,policy=v,changed=sum(q['menus']['r8b']!=q['menus']['r8'] for q in sub),**summary(metrics))
                t.append(out)
                if a=='all' and not step:ls.extend(metrics)
                if step==0:print(a,v,out['hit'],out['wrong'],out['exposed'],out['changed'])
    table(D/'nearby_trials.csv',ls);table(D/'nearby_summary.csv',t)
if __name__=='__main__':
    if sys.argv[1]=='plan':design()
    elif sys.argv[1]=='collect':collect()
    else:run(*map(int,sys.argv[1:]))
