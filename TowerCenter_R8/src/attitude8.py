"""Paired yaw experiments with physically re-rendered imagery and held-out layouts.
Only the orientation-adjudication layer has access to the true rotations. The datum arm is explicit.
"""
from base8 import *
from axis8 import parallel,opposite
from twist8 import warp_raw,rotation,I,degrees
from native8 import rotations,frame_path
from fresh8 import observed_base
from review8 import source,stage,scoring,dest,locked,spec,TILT,TRANSFER
def names(case):
    return {'same':'same','datum':'same','world':'world','stable':'stable','reverse':'return','relative':'return',
            'sitesame':'same','sitereverse':'return'}[case]
def rawpair(case,a,q):
    part,tag=spec(case)
    return [pic(frame_path(part,a,q['id'],k)) for k in ['lower',names(case)]]
def correct(case,both,q):
    if case in ('same','sitesame'):return parallel(*both,PP,F)
    if case=='datum':
        meter=rotation(q['mount'])@rotation(q['datum_error'])
        return parallel(*both,PP,F,datum=meter)
    views,alignment=opposite(*both,PP,F)
    if case=='relative' and views is not None:
        # Keep the identical inter-frame estimate and remove only the first rectification.
        y=alignment['correction1'].T@alignment['correction2']
        views=warp_raw(*both,I,y,PP,F)
        alignment.update(correction1=I,correction2=y,reason='relative_only',estimated_deg=0.)
    return views,alignment
def evaluate(case,a,q,v,family):
    both=rawpair(case,a,q)
    views,info=correct(case,both,q)
    if views is None:return scoring(case,a,q,v,family,None,alignment=info)
    observations=observed_base(views,2)
    result=stage(observations,lambda:views,2)
    truth=rotations(q)
    r=(info['correction1']@truth['lower'],info['correction2']@truth[names(case)])
    return scoring(case,a,q,v,family,result,R=r,alignment=info)
def run(arms,lane,lanes,conditions):
    locked();start=time.perf_counter();count=0
    base=conditions[0]
    assert all(spec(c)==spec(base) for c in conditions)
    for j,(a,q,v,family) in enumerate(source(base,arms)):
        if j%lanes!=lane:continue
        for case in conditions:
            p=dest(case,a,q['id'])
            if p.exists():continue
            val=evaluate(case,a,q,v,family)
            save(p,val);count+=1
            if count%18==0 or count==1:print(case,a,q['id'],count,round(time.perf_counter()-start,1),flush=True)
    print('complete',arms,lane,lanes,conditions,count,round(time.perf_counter()-start,1),flush=True)
if __name__=='__main__':run(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4:]or TILT)
