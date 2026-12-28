"""Additional camera draw for a separate, post-A repair. Same physical assets and
the same 2m comparison. Do not mix with the primary analysis of the first batch."""
from base8 import *
from protocol8 import locked
from scenes8 import capture
from fresh8 import observed_base,probe_path
def design():
    locked();sim_path()
    from holdout import poses
    old={q['yaw']for r in ['main','turn','border','blank']for q in poses8(r)}
    for k in ['confirm','adapt','extra','r5','r6','edge_dev','edge_hold']:
        old.update(q['yaw']for q in read(R7/f'design/{k}.json')['poses'])
    g=np.random.default_rng(8647771)
    recs=poses(8658114)[:216]
    for j,q in enumerate(recs):
        assert q['yaw']not in old
        d=g.uniform(-math.pi,math.pi)
        q.update(id=f'w8{j:03d}',shift=[.15*math.cos(d),.15*math.sin(d)],tags=[0,2])
    path=A/'repeat8.json'
    if path.exists():assert read(path)['poses']==recs
    else:save(path,dict(utc=utc(),poses=recs,original_policy=sha(A/'policy8.json'),pose_seed=8658114,drift_seed=8647771,
            purpose='After seeing 1 dangerous list out of 864 in R8-A. Verify a separate consensus-based variant on 216 fresh paired positions x 4 renderings. Exactly 2m vertical / 0.15m unknown lateral. Repeated assets, no new real station. No change to the original R8-A study.'))
    print('repeat draw',len(recs),read(path)['utc'],flush=True)
def ready(arms):
    for a in arms:
        st=time.perf_counter();count=0;pending=0
        for j,q in enumerate(poses8('repeat8'),1):
            p=probe_path('repeat8',a,q['id'])
            if p.exists():continue
            files=[path8('repeat8',a,q['id'],t)for t in (0,2)]
            if not all(fp.exists()for fp in files):pending+=1;continue
            z=observed_base([pic(fp) for fp in files],2)
            save(p,z);count+=1
            if count%24==0 or count==1:print('ready',a,j,count,round(time.perf_counter()-st,1),flush=True)
        print('complete',a,count,'pending',pending,round(time.perf_counter()-st,1),flush=True)
if __name__=='__main__':
    if sys.argv[1]=='design':design()
    elif sys.argv[1]=='capture':capture(sys.argv[2],['repeat8'])
    elif sys.argv[1]=='ready':ready(sys.argv[2])
