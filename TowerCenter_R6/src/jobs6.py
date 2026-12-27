"""Input routing for both matchers. Never supply pose coordinates, depth, site or drift to a matcher."""
from base6 import *
from r5model import locate5
from matcher6 import locate6

VERSIONS=['src/matcher6.py','src/profiles6.py','src/motion6.py','src/optics6.py']
CALIBRATED=VERSIONS+['src/register6.py','src/exposure6.py','src/gate6.py']
FINAL=CALIBRATED+['src/final6.py']
R5FILES=['reference/'+n+'.py' for n in ('joint5','vision5','rim','r5model')]
def codehash(version,batch='release'):
    selected={'dev1':VERSIONS,'dev2':CALIBRATED}.get(batch,FINAL)
    return {s:sha(ROOT/s) for s in (selected if version=='r6' else R5FILES)}
def shift_light(img,sign):
    # Exposure and recompression probe. Both algorithms see the same alternate image.
    a,b=(1.16,6.) if sign>0 else (.84,-6.)
    lut=np.rint(np.clip(np.arange(256)*a+b,0,255)).astype('u1')
    adjusted=cv.LUT(img,lut)
    ok,bits=cv.imencode('.jpg',adjusted,[cv.IMWRITE_JPEG_QUALITY,82])
    assert ok
    return cv.imdecode(bits,cv.IMREAD_COLOR)

def extra_cases(part):
    path=A/f'{part}_aux.json'
    if path.exists():return read(path)
    mapping={}
    for j,r in enumerate(plan(part)):
        if part=='old':
            if r['id'] not in pilot():continue
        elif 5 not in r['levels']:continue
        mapping[r['id']]=1 if len(mapping)%2==0 else -1
    assert len(mapping)==72
    save(path,mapping);return mapping

def spec(part,mode):
    extra=extra_cases(part)
    for r in plan(part):
        i=r['id']
        if mode=='main':levels=[(15,'original')]
        elif mode=='zero':levels=[(0,'original')]
        elif mode=='extra':levels=[(cm,'original') for cm in [5,30] if i in extra]
        elif mode=='light':levels=[(15,'bright' if extra[i]>0 else 'dark')] if i in extra else []
        elif mode=='negative':levels=[(15,'duplicate'),(15,'invalid'),(15,'masked')] if i in extra else []
        else:raise ValueError(mode)
        if levels:yield i,levels

def pair_input(part,arm,uid,cm,dz,appearance,im=None):
    if im is None:im=pic(viewpath(part,arm,uid))
    if appearance=='duplicate':return im,im
    if appearance=='invalid':
        # Real frame of a different orientation and pose. Counterfactual, not part of success rates.
        second=plan(part)[(int(uid[-3:])+73)%216]['id']
        return im,pic(viewpath(part,arm,second))
    upper=pic(viewpath(part,arm,uid,cm,dz))
    if appearance=='masked':
        # Only the negative-control generator sees the scene. Remove the entire
        # selected structure in the second image, leaving the rest of the scene intact.
        box=clicks(part,arm)[uid]
        r=next(x for x in plan(part) if x['id']==uid)
        s=r['h']/(r['h']+dz)
        p=PP+(np.array([box['u'],box['v']])-PP)*s-(cm*.01)*np.array(r['dir'])*F/(r['h']+dz)
        rad=int(math.ceil(1.05*box['side']*s+10))
        cv.circle(upper,tuple(np.rint(p).astype(int)),rad,(118,118,118),-1)
        return im,upper
    if appearance!='original':upper=shift_light(upper,1 if appearance=='bright' else -1)
    return im,upper

def folder(batch,part,mode,version,a):
    return C/'raw'/batch/part/mode/version/a

def verify_lock(batch,part):
    if batch.startswith('dev'):
        assert part=='old';return
    m=read(A/f'lock_{batch}.json')
    assert part in m['parts']
    for name,h in m['hash'].items():assert sha(ROOT/name)==h,name

def infer(batch,part,mode,version,a):
    verify_lock(batch,part)
    dest=folder(batch,part,mode,version,a)
    stamp=dest/'method.json'
    src=codehash(version,batch)
    if batch=='dev1':matcher=locate6
    elif batch=='dev2':from register6 import locate as matcher
    else:from final6 import locate as matcher
    if stamp.exists():assert read(stamp)==src,'Do not change an existing batch'
    else:save(stamp,src)
    menu=clicks(part,a)
    jobs=list(spec(part,mode))
    st=time.perf_counter();n=0
    for j,(i,levels) in enumerate(jobs,1):
        if i not in menu:continue
        path=dest/(i+'.json')
        if path.exists():continue
        im=pic(viewpath(part,a,i));click=menu[i]
        box={k:click[k] for k in ('n','theta','side','u','v')}
        out=[]
        for cm,scenario in levels:
            for dz in ([2] if mode=='negative' else [2,5]):
                x,y=pair_input(part,a,i,cm,dz,scenario,im)
                start=time.perf_counter()
                if version=='r6':ans=matcher(x,y,box,PP,F,dz)
                elif version=='r5':
                    ans=locate5(x,y,box,PP,F,dz)
                    ans['move_x'],ans['move_y']=ans.pop('est_move')
                    ans['reason']='accepted' if ans['accepted'] else 'r5_gate'
                else:raise ValueError(version)
                out.append(dict(id=i,arm=a,cm=cm,dz=dz,scenario=scenario,mode=mode,version=version,
                    click_u=box['u'],click_v=box['v'],elapsed_ms=1000*(time.perf_counter()-start),**ans))
                n+=1
        save(path,out)
        if j%24==0:print(batch,part,mode,version,a,j,n,round(time.perf_counter()-st,2),flush=True)
    print('finished',batch,part,mode,version,a,n,round(time.perf_counter()-st,2),flush=True)
if __name__=='__main__':
    batch,part,modes,versions=sys.argv[1:5]
    for mode in modes.split(','):
        for arm in sys.argv[5:] or ARMS:
            for ver in versions.split(','):infer(batch,part,mode,ver,arm)
