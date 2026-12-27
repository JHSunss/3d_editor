"""Retrospective motion and single-band diagnostics on the pre-existing R5 frames."""
from base6 import *
from motion6 import fit
from twoheight import locate
def probe(a,cm):
    anchors=clicks('old',a)
    gt={q['id']:q for q in plan('old')}
    start=time.perf_counter();out=[]
    for j,(uid,box) in enumerate(anchors.items(),1):
        p=pic(viewpath('old',a,uid));r=gt[uid]
        g0=cv.cvtColor(p,cv.COLOR_BGR2GRAY)
        for dz in [2,5]:
            z=pic(viewpath('old',a,uid,cm,dz))
            ti=time.perf_counter()
            obs=fit(g0,cv.cvtColor(z,cv.COLOR_BGR2GRAY),PP)
            elapsed=(time.perf_counter()-ti)*1000
            if obs is None:
                out.append(dict(arm=a,id=uid,cm=cm,dz=dz,accepted=False,status='no_tracks'))
                continue
            move=dz*(PP-[obs['fx0'],obs['fy0']])/F
            ti=time.perf_counter()
            pred=locate(p,z,box,PP,F,dz,move)
            timing=(time.perf_counter()-ti)*1000
            # truth below, only for diagnosis
            actual=np.array(r['dir'])*.01*cm
            target=(np.array([r['gt_u'],r['gt_v']])-PP)*r['h']/F
            err=math.dist([pred['ex'],pred['ey']],target)
            ok=pred['accepted']
            out.append(dict(arm=a,id=uid,cm=cm,dz=dz,**obs,**pred,flow_ms=elapsed,scale_ms=timing,
                move_error=np.linalg.norm(actual-move),error=err,h=r['h'],radius=r['offset'],
                status=('hit' if err<=.5 else 'wrong') if ok else 'rejected'))
        if j%40==0 or j==len(anchors):
            print(a,cm,j,round(time.perf_counter()-start,1),
                [(dz,sum(q['status']=='hit' and q['dz']==dz for q in out),sum(q['status']=='wrong' and q['dz']==dz for q in out)) for dz in (2,5)],flush=True)
            table(D/f'probe{cm}_{a}.csv',out)
if __name__=='__main__':
    for cm in list(map(int,sys.argv[1:])) or [15,0]:
        for a in ARMS:probe(a,cm)
