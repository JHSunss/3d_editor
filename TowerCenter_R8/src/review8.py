"""One immutable record per pair. Final menus are computed before opening the reference."""
from base8 import *
from protocol8 import locked
from center8 import complete,shortlist,filter_pool,signals,need_search,expand
from ground8 import evalcard,EYE
from fresh8 import aligned_pair,probe_path
from twist8 import degrees
from turn7 import rotvec,rotation
def dest(case,a,i):return C/'reviewed'/case/a/(i+'.json')
NOMINAL=['main','z5','drift','border','blank','transfer']
TILT=['same','reverse','datum','relative','stable','world']
TRANSFER=['sitesame','sitereverse']
@functools.lru_cache(None)
def external():return read(A/'transfer.json')
def spec(case):
    if case in ['transfer']+TRANSFER:return 'transfer',2
    if case in TILT:return 'turn',2
    if case not in NOMINAL:raise ValueError(case)
    return ('main' if case in ('main','z5','drift') else case),dict(z5=5,drift=12).get(case,2)
def source(case,arms=None):
    part,tag=spec(case)
    if part=='transfer':
        for a,items in external()['groups'].items():
            m=external()['models'][a]
            for q in items:
                if case=='transfer' or q['turn']:
                    yield a,q,m['vertices'],m['kind']
    else:
        for a in arms or ARMS:
            for q in poses8(part):yield a,q,verts(a)if part!='blank'else [],('BIM' if a in 'bf' else '3DGS')
def base_record(case,a,q,v,family):
    p,tag=spec(case)
    return dict(case=case,arm=a,id=q['id'],family=family,n=len(v),dz=dz8(tag),actual=actual(q,tag),
         truth=truth_xy(q).tolist(),h=q['h'],r=q['offset'],h_ref=q['h_ref'],r_ref=q['r_ref'],yaw=q['yaw'],
         xy=[q['dx'],q['dy']],active=True)
def workflow(z,more):
    cards,s=complete(z,more,F)
    menus={'r7':[c['box']['rank']for c in z['cards']]}
    for method in ('foreground','plane','preview','basic','pool','retain','r8'):
        menus[method]=[x['rank'] for x in shortlist(s,method)]
    return cards,s,menus
def stage(z,pictures,tag):
    pool=filter_pool(signals(z,F))
    needs=len(z['cards'])==5 and need_search(pool)and not any(x['low_margin']<0 for x in pool)
    more=expand(*pictures(),z,PP,F,dz8(tag)) if needs else []
    return workflow(z,more)
def scoring(case,a,q,v,family,computation,R=(EYE,EYE),alignment=None):
    context=base_record(case,a,q,v,family)
    if alignment is not None:context['alignment']=alignment
    if computation is None:
        context.update(active=False,menus={k:[] for k in ['r7','r8','retain','basic','pool','foreground','plane','preview']},cards=[])
        return context
    cards,s,menus=computation
    ix={x['rank']:x for x in s}
    part,tag=spec(case)
    out=[]
    for j,c in enumerate(cards,1):
        b=c['box'];q0=c['result']
        assert b['rank']==j and b['source']in (0,dz8(tag))
        label=evalcard(q,v,c,tag,R)
        values={k:q0[k]for k in ('ex','ey','move_x','move_y','hat_h','ratio','score','gap','tone_mad','fx0','fy0','dominant','lift_u','lift_v','lift_s')if k in q0}
        feat={k:ix[j][k]for k in ('rho','boundary','matched_m','anchor_m','low_margin','up_margin','near','width','own','opp','source_ok','other_ok') if j in ix and k in ix[j]}
        out.append(dict(box=b,measurement=values,features=feat,**label))
    context.update(menus=menus,cards=out)
    if alignment is not None:context.update(residual=[x.tolist()for x in R],residual_angle=[degrees(x) for x in R],
              shift_angle=degrees(R[1]@R[0].T))
    return context
def evaluate(case,a,q,v,family):
    part,tag=spec(case);uid=q['id'];p=probe_path(part,a,uid,tag)
    def images():return aligned_pair(part,a,uid,tag)
    if not p.exists():raise FileNotFoundError(p)
    z=read(p)
    computation=stage(z,images,tag)
    return scoring(case,a,q,v,family,computation)
def run(arms,lane=0,lanes=1,scenarios=NOMINAL):
    locked()
    for case in scenarios:
        start=time.perf_counter();num=0
        for j,(a,q,v,family) in enumerate(source(case,arms)):
            if j%lanes!=lane:continue
            p=dest(case,a,q['id'])
            if p.exists():continue
            res=evaluate(case,a,q,v,family)
            save(p,res);num+=1
            if num%72==0 or num==1:print(case,a,q['id'],num,round(time.perf_counter()-start,1),flush=True)
        print('complete',case,num,round(time.perf_counter()-start,1),flush=True)
if __name__=='__main__':
    run(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4:] or NOMINAL)
