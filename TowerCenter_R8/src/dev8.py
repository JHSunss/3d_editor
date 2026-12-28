"""Development uses the archived R7 experiments only. Read the actual paired pixels.
The label functions are separate, and are not inputs to observations or menu rules.
"""
from base8 import *
from probe8 import observations,center
from design_b import build
def oldfile(split,a,i,tag):
    name='extra2' if tag==12 else 'image'+str(tag)
    return R7/'cache/views'/split/a/i/(name+'.jpg')
def cached_r7(split,a,i,tag):
    z='aux' if tag==12 else str(tag)
    path=R7/'cache/candidates'/split/a/(i+'_'+z+'.npz')
    with np.load(path,allow_pickle=False)as data:return data['x']
def legacy_menus(split,a,tag):
    key='aux' if tag==12 else 'z'+str(tag)
    return read(R7/'runs/B'/split/key/('menus_'+a+'.json'))
def dev_path(split,a,i,tag):
    return C/'dev'/split/str(tag)/a/(i+'.json')
def devread(split,a,i,tag=2):return read(dev_path(split,a,i,tag))
def devposes(split):return read(R7/'design'/(split+'.json'))['poses']
def scan(split,arms,tag,lane,lanes):
    legacy_ok()
    if isinstance(arms,str) and arms.startswith('S'):arms=arms.split(',')
    for a in arms:
        ref=legacy_menus(split,a,tag)
        st=time.perf_counter();changed=0
        for j,q in enumerate(devposes(split)):
            if j%lanes!=lane:continue
            i=q['id'];p=dev_path(split,a,i,tag)
            if p.exists():continue
            first,upper=[pic(oldfile(split,a,i,z)) for z in (0,tag)]
            x,y=[cached_r7(split,a,i,z) for z in (0,tag)]
            m=build(first,x,upper,y,dz8(tag))['paired']
            target=ref[i]['paired']
            assert len(m)==len(target)
            for u,v in zip(m,target):
                assert all(abs(u[k]-v[k])<1.e-5 for k in ('n','u','v','side','theta','source','rank'))
            z=observations(first,upper,PP,F,dz8(tag),(x,y),m)
            save(p,z)
            changed+=1
            if changed==1 or changed%24==0:print(split,a,tag,lane,j,changed,round(time.perf_counter()-st,1),flush=True)
        print('complete',split,a,tag,lane,changed,round(time.perf_counter()-st,1),flush=True)
def compare():
    old=rows(R7/'results/all_buttons.csv')
    old={(r['arm'],r['id'],int(r['rank'])):r for r in old if r['policy']=='paired'}
    count=0;bad=0;err=[]
    for a in ARMS:
        for q in devposes('confirm'):
            i=q['id'];v=devread('confirm',a,i)
            for ca in v['cards']:
                b,res=ca['box'],ca['result'];s=old[a,i,b['rank']]
                count+=1
                assert (s['accepted']=='True')==res['accepted'] and s['reason']==res['reason'],(a,i,b['rank'])
                if res['accepted']:
                    error=math.dist([res['ex'],res['ey']],truth_xy(q))
                    err.append(abs(float(s['error'])-error))
                    bad+=int(error>.500000001)
    assert count==len(old) and max(err)<1.e-5 and bad==118
    print('R7 original all 4320 decisions re-run and verified',count,bad,max(err))
if __name__=='__main__':
    if sys.argv[1]=='verify':compare()
    else:scan(sys.argv[1],sys.argv[2],*map(int,sys.argv[3:]))
