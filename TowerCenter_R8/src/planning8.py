"""Specify unseen camera, layout, and mounting-bias conditions separately from the solver."""
from base8 import *
from native8 import ext_import
def additions(rng,q,tag,magnitude):
    def tilt(amount):
        t=rng.uniform(-np.pi,np.pi)
        return [amount*math.cos(t),amount*math.sin(t),0.]
    shift=tilt(rng.uniform(.015,.34))[:2]
    return dict(q,id=tag,shift=shift,mount=tilt(magnitude),jitter=tilt(rng.uniform(.10,.65)),
         datum_error=tilt(.15),yaw_error=float(rng.choice([-1.,1.])*rng.uniform(.20,1.25)))
def set_once(p,obj):
    file=A/(p+'.json')
    if file.exists():assert read(file)==json.loads(json.dumps(obj,default=lambda v:v.tolist()))
    else:save(file,obj)
def turn():
    sim_path()
    from holdout import poses
    rng=np.random.default_rng(855782)
    array=poses(8827503)
    pilot=[]
    for cell in range(36):
        for j in sorted(rng.choice(6,2,replace=False)):
            q=array[cell*6+j]
            pilot.append(additions(rng,q,'y'+str(len(pilot)).zfill(3),1.50))
    assert {q['yaw'] for q in pilot}.isdisjoint({q['yaw'] for p in ['main','border','blank']for q in poses8(p)})
    set_once('turn',dict(poses=pilot,seed=855782,source=8827503,steps=['lower','same','return','stable','world'],
       design='72 fresh poses per source; actual camera rotation and native rendering. Each workflow receives exactly two static views. One common lower frame, 2 m rise and 0.015 to 0.34 m unknown XY. Pre-exposure yaw change ~0 or ~180 deg (+/-0.20 to 1.25 error). Fixed mount tilt 1.5 deg. Except stable, extra random inter-shot tilt .10 to .65 deg. World rotates the camera independently of a common world-referenced 1.5 deg error, violating the mount hypothesis.'))
    print('native',len(pilot))
def transfer():
    ext=ext_import()
    from holdout import poses
    cfg=read(A/'layouts.json')
    used={q['config']['seed']for k in ['holdout','detail_new','uncertain']for q in read(P/'TowerOrbit_R5/data'/(k+'.json'))}
    assert len({q['seed']for q in cfg}-used)==120
    models={};groups={};by=Counter()
    for j,c in enumerate(cfg):
        a=c['id'];models[a]=ext.geometry(a)
        seq=by[c['type']];by[c['type']]+=1
        g=np.random.default_rng(821944+j)
        base=poses(8200370+j);arr=[]
        for h in range(6):
            ir=(h+seq)%6
            r=base[6*(6*h+ir)+g.integers(6)]
            z=additions(g,r,'u'+str(h),g.uniform(.75,1.5))
            z.update(coat='red' if (h+seq//6)%2 else 'zinc',turn=bool((h+seq//3)%3==0))
            assert r['h']>models[a]['above']
            arr.append(z)
        groups[a]=arr
        if j%20==19:print('geometry',len(groups),flush=True)
    for k in by:
        assert by[k]==24
        assert set(Counter((z['h_ref'],z['r_ref']) for a,items in groups.items() if models[a]['kind']==k for z in items).values())=={4}
    set_once('transfer',dict(models=models,groups=groups,
     goal='120 new layouts x 6 distinct positions; 24 layouts of each of four lattice and one single-pole type. Two finishes across images. All have a level pair. Two positions per layout also have same-heading and opposed-heading trials at .75-1.50 degree mounting bias. All motion unknown except measured 2m vertical separation. Source layouts and shadings never used to detect or match.'))
    print(by)
def seal():
    file=A/'native_protocol.json'
    if not file.exists():
        save(file,dict(utc=utc(),sources=codehash([ROOT/'src'/x for x in ['native8.py','planning8.py','layouts8.cjs','base8.py']]+
            [A/(k+'.json')for k in ['capture','layouts','turn','transfer']]),
            extra={'geometry_helper':sha(R7/'src/external7.py')},
            experiment='Native views are sealed until the policy and tilt-compensation method are fixed. The same 36 height and offset cells as R7 are used to sample a different draw of camera poses. Real data and phone results are unavailable.'))
    check(file)
if __name__=='__main__':
    for op in sys.argv[1:]:dict(turn=turn,transfer=transfer,seal=seal)[op]()
