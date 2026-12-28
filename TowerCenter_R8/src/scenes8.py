"""Observed data prepared before validation. Only the simulator and scorer see true poses."""
from base8 import *
def design():
    legacy_ok();sim_path()
    from holdout import poses
    seen=set()
    for prev in ['r5','r6','adapt','confirm','extra','edge_dev','edge_hold']:
        seen.update(q['yaw'] for q in read(R7/'design'/(prev+'.json'))['poses'])
    for split,prefix,seed in [('main','z8',8429051),('border','e8',8022135),('blank','n8',8104471)]:
        rng=np.random.default_rng(seed)
        points=poses(seed+17)[:216]
        if split=='main':chosen=points
        elif split=='border':chosen=points[:72]
        else:chosen=points[:36]
        for j,q in enumerate(chosen):
            angle=rng.uniform(-np.pi,np.pi)
            alt=rng.uniform(-np.pi,np.pi);length=rng.uniform(.015,.34)
            offset=.15 if split=='main' else rng.uniform(.02,.32)
            q.update(id=prefix+f'{j:03d}',shift=[offset*math.cos(angle),offset*math.sin(angle)],
                     shift_aux=[length*math.cos(alt),length*math.sin(alt)],tags=[0,2,5,12] if split=='main' else [0,2])
            if split!='main':
                y=((j%6+rng.random())*60.);c=math.cos(math.radians(y));s=math.sin(math.radians(y))
                if split=='border':
                    h0=[6.25,8.,10.5][j//24];h=h0+rng.uniform(-.24,.24);lev=[.76,.88,.97,1.045][(j//6)%4]
                    x0=rng.uniform(-.42,.42)*W/2;y0=(-1 if j%2 else 1)*(lev+rng.uniform(-.018,.018))*H/2
                else:
                    h=h0=rng.uniform(6.,20.);lev=None
                    x0=rng.uniform(-.5,.5)*W/2
                    # Keep even the base of the full tower site far outside both views.
                    m=(38+h+2)*max(V,H-V)/F+10.+rng.uniform(1,3)
                    y0=(-1 if j%2 else 1)*m*F/h
                dx,dy=-np.array([[c,s],[s,-c]])@np.array([x0,y0])*h/F
                q.update(h=h,h_ref=h0,r_ref=lev,yaw=y,dx=dx,dy=dy,offset=math.hypot(dx,dy),gt_u=U+x0,gt_v=V+y0,
                         in_frame=bool(-.5<=U+x0<W-.5 and -.5<=V+y0<H-.5))
            assert q['yaw'] not in seen;seen.add(q['yaw'])
        spec=dict(split=split,seed=seed,arms=list(ARMS),poses=chosen)
        p=A/(split+'.json')
        if p.exists():assert read(p)==json.loads(json.dumps(spec,default=lambda x:x.tolist()))
        else:save(p,spec)
        print(split,len(chosen))
    spec=A/'capture.json'
    if not spec.exists():
        save(spec,dict(utc=utc(),sources=codehash([ROOT/'src/scenes8.py',ROOT/'src/base8.py']+[A/(s+'.json')for s in ('main','border','blank','geometry')]),
         purpose='R8 compares received clicks and full displayed menus to unaltered R7. No scoring the sealed main or stress trials before final policy lock. New poses on repeated assets; development uses R7 cases.',
         modes='Main 216 poses x 4, nominal +2m with 15cm drift. Same first frame reused at +5m. Tag 12 is +2m and a new 1.5-34cm xy drift. Border 72 times 4. Blank 36 times 4 with the target outside both images. Above-plane heights or horizontal translations not given to estimator.'))
    check(spec)
def capture(arms,sets):
    check(A/'capture.json');sim_path()
    from simulator import Simulator
    for a in arms:
        st=time.perf_counter();s=Simulator(a)
        for part in sets:
            made=0
            for j,q in enumerate(poses8(part),1):
                for tag in q['tags']:
                    dst=path8(part,a,q['id'],tag)
                    if dst.exists():continue
                    tmp=dst.with_suffix('.staging')
                    s.decoded(q,actual(q,tag),dh=dz8(tag),seq={0:0,2:150,5:154,12:176}[tag],path=tmp)
                    tmp.replace(dst);made+=1
                if j%12==0 or j==1:print(a,part,j,made,round(time.perf_counter()-st,1),flush=True)
        s.close();del s
        print('complete',a,round(time.perf_counter()-st,1),flush=True)
def detect(arms,sets):
    check(A/'capture.json');legacy_ok()
    from api7 import candidates
    for a in arms:
        for part in sets:
            st=time.perf_counter();made=0
            for j,q in enumerate(poses8(part),1):
                for tag in q['tags']:
                    dst=features8(part,a,q['id'],tag)
                    if dst.exists():continue
                    im=path8(part,a,q['id'],tag)
                    if not im.is_file():continue
                    x=candidates(pic(im))
                    dst.parent.mkdir(exist_ok=True,parents=True)
                    tmp=dst.with_suffix('.building')
                    with tmp.open('wb') as f:np.save(f,x,allow_pickle=False)
                    tmp.replace(dst);made+=1
                if j%24==0 or j==1:print('detect',a,part,j,made,round(time.perf_counter()-st,1),flush=True)
            print('complete',a,part,made,round(time.perf_counter()-st,1),flush=True)
if __name__=='__main__':
    if sys.argv[1]=='design':design()
    else:{'capture':capture,'detect':detect}[sys.argv[1]](sys.argv[2],sys.argv[3:]or ['main','border','blank'])
