"""Generate the matched pairs before evaluation. Only here is pose data used to render and
simulate a correct click, by the same 20 cm RMS rule used in R5.
"""
from base6 import *
SEEDS={'test':(6817213,984211),'retest':(835973,4061027),'confirm':(9021357,604991)}
def setup(part):
    from holdout import poses
    s,d=SEEDS[part]
    records=poses(s)[:216]
    old=plan('old')
    assert set(x['yaw'] for x in records).isdisjoint(r['yaw'] for r in old)
    rnd=np.random.default_rng(d)
    for g in range(36):
        extra=set(rnd.choice(6,2,replace=False).tolist())
        for i in range(6):
            r=records[g*6+i];t=rnd.uniform(-np.pi,np.pi)
            r.update(id={'test':'a','retest':'b','confirm':'c'}[part]+r['id'],dir=[math.cos(t),math.sin(t)],
                     levels=[15,5,30] if i in extra else [15])
    assert len({r['id'] for r in records})==216
    f=A/(part+'.json')
    if f.exists():
        assert read(f)['poses']==records;return
    refs=[R5/'src'/(n+'.py') for n in ['joint5','project5','simulator','choose5','vision5','rim','extension']]
    refs+=[R4/'src'/(n+'.py') for n in ['policy4','score4','precompute','holdout','peers']]
    refs+=[R4/'design/locked.json',R5/'design/lock.json',R5/'design/extension.json',R3/'design/protocol.json',
        G/'design/inputs.json',G/'src/splat.py',R3/'src/render.py',R3/'src/raster.py']
    save(f,dict(utc=utc(),seeds=[s,d],poses=records,source_hashes=src_hashes(refs),camera=[W,H,F,U,V],
       participants=TITLES,height_changes=[2,5],primary_dz=2,primary_cm=15,extra_cm=[5,30],
       outcomes='One frozen R5 click. A hit is an accepted result within 0.50 horizontal m of the axis from the initial camera station. Rejection is not a hit. An accepted point farther than 0.50 m is a wrong acceptance.',
       goal='Primary: zero wrong, at least as many successes as R5 on the same accepted first clicks in each of the BIM and GS media. Also examine each of the four appearance groups, overall and all starts. 5 m is a control. Extra drift magnitudes use 2 poses per cell, same direction and imagery seed.',
       restrictions='No tower height, structure size, site, realized horizontal drift or azimuth in the matcher. Rectified nadir, calibrated intrinsics, constant orientation, measured vertical displacement. No second click. Independent repeated poses of same two sites, not new towers.'))
    print(part,sha(f))
def render(part,arms):
    from simulator import Simulator
    for a in arms:
        start=time.perf_counter();sim=Simulator(a);n=0
        for j,r in enumerate(plan(part),1):
            for cm,dz in [(0,0)]+[(cm,dz) for cm in r['levels'] for dz in (2,5)]:
                dest=viewpath(part,a,r['id'],cm,dz)
                if not dest.exists():
                    sim.decoded(r,move=np.array(r['dir'])*(.01*cm),dh=dz,seq=150 if dz else 0,path=dest)
                n+=1
            if j%12==0 or j==1:print('render',a,j,n,round(time.perf_counter()-start,2),flush=True)
        sim.close()
        assert n==936
        print('done',a,n,flush=True)
def proposal(im):
    from precompute import raw
    from peers import support
    from choose5 import make_menu
    a=raw(im)[1]
    if len(a)<360:
        p=np.zeros((360-len(a),a.shape[1]),'f');p[:,5]=1.;p[:,6]=3.
        a=np.vstack([a,p])
    a=np.asarray(a)
    return make_menu(np.column_stack((a,support(a))))
def prepare(part,arms,partial=False):
    from choose5 import human
    if part=='old':
        for a in arms:
            menu=read(R5/f'design/menu_test_{a}.json')
            for r in plan('old')[::37]:
                expected=menu[r['id']]
                m=proposal(pic(viewpath(part,a,r['id'])))
                assert [q['index'] for q in m]==[q['index'] for q in expected],(a,r['id'],m,expected)
            print('R5 order confirmed',a,flush=True)
        return
    for a in arms:
        st=time.perf_counter();menus={};choices={};evidence=[]
        for j,r in enumerate(plan(part),1):
            uid=r['id'];p=viewpath(part,a,uid)
            dest=C/'menu'/part/a/(uid+'.json')
            if not dest.exists():
                if partial and not viewpath(part,a,uid,15,5).is_file():continue
                m=proposal(pic(p));save(dest,m)
            menus[uid]=read(dest)
            b,obs=human(a,r,menus[uid]);evidence+=obs
            if b:choices[uid]={k:v for k,v in b.items() if k!='rating'}
            if j%36==0:print('menu',a,j,round(time.perf_counter()-st,1),flush=True)
        if len(menus)==216:
            save(A/f'{part}_menu_{a}.json',menus)
            save(A/f'{part}_clicks_{a}.json',choices)
            table(A/f'{part}_choices_{a}.csv',evidence)
            print('menus completed',a,len(menus),flush=True)
def audit(part):
    out=[]
    for a in ARMS:
        for r in plan(part):
            i=r['id']
            for cm,dz in [(0,0)]+[(cm,dz) for cm in r['levels'] for dz in (2,5)]:
                path=viewpath(part,a,i,cm,dz)
                if part=='old' and dz and i not in clicks(part,a):continue
                out.append(dict(arm=a,id=i,cm=cm,dz=dz,relative=path.relative_to(S).as_posix(),sha256=sha(path)))
    table(A/f'{part}_renders.csv',out)
    print('audited',part,len(out))
if __name__=='__main__':
    cmd,part=sys.argv[1:3];arms=sys.argv[3:] or ARMS
    if cmd=='design':setup(part)
    if cmd=='render':render(part,arms)
    if cmd=='prep':prepare(part,arms)
    if cmd=='partial':prepare(part,arms,True)
    if cmd=='audit':audit(part)
