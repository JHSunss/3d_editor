"""Only front-end computations on sealed image pairs. No reference or scoring imports."""
from base8 import *
from probe8 import observations
from support8 import annotate
from contour8 import contour
from api7 import candidates
def probe_path(part,a,i,tag=2):
    return C/'measured'/part/str(tag)/a/(i+'.json')
def aligned_pair(part,a,i,tag):
    if part=='transfer':
        return [pic(C/'native'/part/a/i/(s+'.jpg'))for s in ('base','up')]
    return [pic(path8(part,a,i,k)) for k in [0,tag]]
def observed_base(im,tag,det=None,extra_diagnostics=False):
    obs=observations(*im,PP,F,dz8(tag),det)
    trace=annotate(obs,F)
    # The archived raw cards remain unchanged. The additional contour traces
    # are used to audit variants or unsupported candidates.
    for x in trace:
        if x['rho']>=1.30 and (extra_diagnostics or x['rho']>=1.4):
            q=obs['cards'][x['rank']-1]
            q['lines']=contour(*im,q)
    return obs
def prepare(arms,scenarios):
    check(A/'capture.json');legacy_ok()
    for a in arms:
        for case in scenarios:
            part=case if case in ['border','blank']else 'main'
            tag={'z5':5,'drift':12}.get(case,2)
            st=time.perf_counter();made=0;skips=0
            for j,q in enumerate(poses8(part),1):
                i=q['id'];p=probe_path(part,a,i,tag)
                if p.exists():continue
                both=[features8(part,a,i,t)for t in (0,tag)]
                if not all(path.exists()for path in both):skips+=1;continue
                det=[np.load(f,allow_pickle=False)for f in both]
                im=aligned_pair(part,a,i,tag)
                z=observed_base(im,tag,det)
                save(p,z);made+=1
                if made%36==0 or made==1:print('prepared',a,case,j,made,round(time.perf_counter()-st,1),flush=True)
            print('end',a,case,made,'awaiting inputs',skips,round(time.perf_counter()-st,1),flush=True)
def transferred(lane,lanes):
    check(A/'native_protocol.json');legacy_ok()
    items=read(A/'transfer.json')['groups']
    st=time.perf_counter();made=0
    for j,(a,arr) in enumerate(items.items()):
        if j%lanes!=lane:continue
        for q in arr:
            i=q['id'];p=probe_path('transfer',a,i)
            if p.exists():continue
            if not (C/'native/transfer'/a/i/'up.jpg').is_file():continue
            im=aligned_pair('transfer',a,i,2)
            z=observed_base(im,2)
            save(p,z);made+=1
        if j//lanes%5==0:print('ready',a,made,round(time.perf_counter()-st,1),flush=True)
    print('done',lane,lanes,made)
if __name__=='__main__':
    if sys.argv[1]=='transfer':transferred(*map(int,sys.argv[2:]))
    else:prepare(sys.argv[1],sys.argv[2:] or ['main','z5','drift','border','blank'])
