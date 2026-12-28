"""Fresh, explicitly supplemental challenge for the optional multi-contour review.
New sampling after the local R8-B failure neighbourhoods were explored. Same materials.
"""
from base8 import *
from native8 import mesh_frame,background,ext_import,load_dependencies
from fresh8 import observed_base
from review8 import workflow,stage,scoring
from consensus8 import revise
from multi8 import multiple
from lockb8 import locked_b
from tables8 import one,summary
from neighborhood8 import layout
import gzip
PLAN=A/'extended.json'
def plan():
    locked_b()
    if PLAN.exists():return check(PLAN)
    assert not (C/'extended').exists()
    sim_path()
    from holdout import poses
    g=np.random.default_rng(8944312);ground=[]
    orig=poses(8411118)
    for cell in range(36):
        for j in sorted(g.choice(6,3,replace=False)):
            q=dict(orig[cell*6+j])
            d=g.uniform(-math.pi,math.pi)
            q.update(shift=[.15*math.cos(d),.15*math.sin(d)],id=f'k{len(ground):03d}',step=0)
            ground.append(q)
    used={q['yaw']for k in ('main','turn','repeat8','border','blank') for q in poses8(k)}
    assert not {q['yaw']for q in ground}&used
    local={}
    for name,(orig,vs) in layout().items():
        items=[]
        for step,(radius,height,yaw,shift) in enumerate([(.025,.04,.5,5.),(.15,.25,4.,25.),(.50,.75,15.,180.)],1):
            for j in range(48):
                q=dict(orig)
                angle=g.uniform(-np.pi,np.pi);r=radius*math.sqrt(g.random())
                x=orig['dx']+r*math.cos(angle);y=orig['dy']+r*math.sin(angle)
                z=orig['h']+g.uniform(-height,height);deg=orig['yaw']+g.uniform(-yaw,yaw)
                s=math.sin(math.radians(deg));c=math.cos(math.radians(deg))
                u=U-F*(x*c+y*s)/z;v=V+F*(y*c-x*s)/z
                a0=math.atan2(orig['shift'][1],orig['shift'][0])+math.radians(g.uniform(-shift,shift))
                d=math.hypot(*orig['shift']) if step<3 else g.uniform(.015,.34)
                q.update(dx=x,dy=y,h=z,yaw=deg,offset=math.hypot(x,y),gt_u=u,gt_v=v,
                    shift=[d*math.cos(a0),d*math.sin(a0)],step=step,id=f'm{step}_{j:02d}',in_frame=bool(-.5<=u<W-.5 and -.5<=v<H-.5),
                    noise=int(g.integers(1,10**8)),light=orig['light']if step<3 else int(g.integers(4)))
                items.append(q)
        local[name]=items
    save(PLAN,dict(utc=utc(),sources=codehash([A/'policy8b.json',ROOT/'src/multi8.py',ROOT/'src/votetest8.py',A/'nearby.json']),
       seed=8944312,normal=ground,local=local,
       aim='After 10 local R8-B false options at 5406. Test the fixed multi-contour conflict check on fresh jitter at the SAME 2 anchors plus a distinct non-anchored 108x4 regular set. Report these separately; no pooling. No extra exposure, no rejection of independently leading or clipped contours. Optional; default B stays unchanged.'))
    print(len(ground),'additional ordinary and',sum(map(len,local.values())),'jitter',flush=True)
def computation(images,q,a,v,local):
    z=observed_base(images,2)
    cards,s,mm=stage(z,lambda:images,2)
    r,repair=revise(s);aux,_,review=multiple(s)
    mm['r8b']=[x['rank']for x in r];mm['review']=[x['rank'] for x in aux]
    t=scoring('main',a,q,v,'BIM' if a in ('b','f') else '3DGS' if not local else 'T4',(cards,s,mm))
    t.update(case='local2'if local else 'ordinary2',step=q['step'],consensus=repair,multi=review)
    return t
def run(local,arms,lane=0,lanes=1):
    locked_b();cfg=check(PLAN);sim=load_dependencies()
    from simulator import photometry
    start=time.perf_counter()
    for a in (layout()if local else arms):
        group='local2'if local else 'ordinary2'
        if local:
            orig,v=layout()[a];ls=cfg['local'][a]
            if a=='f':
                e=sim('f');mesh=e.bim;ground=mesh[-1];height=e.steel
            else:
                m=ext_import();mesh=m.mesh(a,orig['coat']);height=mesh[-1];ground=-height
        else:e=sim(a);v=verts(a);ls=cfg['normal']
        for j,q in enumerate(ls):
            if j%lanes!=lane:continue
            p=C/'extended'/group/a/(q['id']+'.json')
            if p.exists():continue
            images=[];bg=background(q)if local else None
            for level in [0,2]:
                path=p.parent/q['id']/(str(level)+'.jpg')
                if not path.exists():
                    if local:
                        im=mesh_frame(mesh,height,ground,bg,q,level,np.eye(3))
                        pixel,quality=photometry(im,q,q['noise']+level)
                        put(path,pixel,quality)
                    else:e.decoded(q,q['shift']if level else [0.,0.],dh=level,seq=150 if level else 0,path=path)
                images.append(pic(path))
            save(p,computation(images,q,a,v,local))
            if (j//lanes)%12==0:print(group,a,lane,j,round(time.perf_counter()-start,1),flush=True)
        if not local or a=='f':e.close();del e
        if local:del mesh
    print('done',lane,round(time.perf_counter()-start,1))
def collect():
    cfg=check(PLAN)
    out=[];long=[];short=[]
    for part,groups in [('ordinary2',{a:cfg['normal']for a in ARMS}),('local2',cfg['local'])]:
        r=[read(C/'extended'/part/a/(q['id']+'.json'))for a,ls in groups.items()for q in ls]
        assert len(r)==(432 if part=='ordinary2'else 288);out+=r
        for a in ['all',*groups]:
            for step in ([0,1,2,3] if part=='local2' else [0]):
                sub=[w for w in r if a in ('all',w['arm'])and step in (0,w['step'])]
                for v in ['r7','r8','r8b','review']:
                    metrics=[dict(one(q,v),step=q['step'])for q in sub]
                    row=dict(case=part,arm=a,step=step,policy=v,changed=sum(q['menus']['r8b']!=q['menus']['review']for q in sub),**summary(metrics))
                    short.append(row)
                    if a=='all' and not step:
                        long.extend(metrics)
                        print(part,a,v,row['hit'],row['wrong'],row['exposed'],row['changed'])
    table(D/'extended_trials.csv',long);table(D/'extended_summary.csv',short)
    with gzip.open(D/'extended.jsonl.gz','wt',encoding='utf-8')as f:
        for z in out:f.write(json.dumps(z,separators=(',',':'))+'\n')
if __name__=='__main__':
    if sys.argv[1]=='plan':plan()
    elif sys.argv[1]=='collect':collect()
    else:run(sys.argv[1]=='local',sys.argv[2],*map(int,sys.argv[3:]))
