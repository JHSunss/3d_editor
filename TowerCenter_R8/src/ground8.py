"""Only used after an image-only observation was made. Observer and metric reference."""
from base8 import *
from itertools import permutations
from shape7 import polygon
EYE=np.eye(3)
def map_pixel(u,rot):
    p=np.asarray(u,dtype=float);flat=p.reshape(-1,2)
    rays=np.c_[(flat-PP)/F,np.ones(len(flat))]@rot.T
    return (PP+F*rays[:,:2]/rays[:,2:3]).reshape(p.shape)
def projection(q,vertices,rise,move):
    ang=math.radians(q['yaw']);s,c=math.sin(ang),math.cos(ang)
    xyz=(np.array(vertices,dtype=float).reshape(-1,2)-[q['dx'],q['dy']])@np.array([[c,s],[s,-c]])-move
    origin=(truth_xy(q)-move)*F/(q['h']+rise)+PP
    return xyz*F/(q['h']+rise)+PP,origin
def visible(pts):
    ar=np.atleast_2d(pts)
    return ((ar>=[-.5,-.5])&(ar<[W-.5,H-.5])).all(axis=1)
def label(q,v,b,tag=2,rotations=(EYE,EYE)):
    nd=int(bool(b['source']));uph=dz8(tag) if nd else 0
    z=q['h']+uph;R=rotations[nd]
    obs=polygon(b);orig=map_pixel(obs,R.T)
    target,o=projection(q,v,uph,actual(q,tag) if nd else [0.,0.])
    projected=map_pixel(target,R)
    center=map_pixel(o,R)
    center_visible=bool(visible(center)[0])
    vc=int(visible(projected).sum())
    consistent=len(v)>=3 and len(v)==b['n']
    seen=bool(len(v)>=3 and center_visible and vc>=len(v)-1)
    distance=float(np.linalg.norm(map_pixel(np.array([b['u'],b['v']]),R.T)-o)*z/F) if len(v) else None
    rms=None;u=0.
    if consistent:
        rms=float(np.sqrt(np.min(np.sum((np.array(list(permutations(target)))-orig)**2,axis=-1).mean(1)))*z/F)
        first=target.astype('f');other=orig.astype('f')
        inter,_=cv.intersectConvexConvex(first,other,handleNested=True)
        u=inter/max(.01,cv.contourArea(first)+cv.contourArea(other)-inter)
    return dict(correct_type=consistent,visible=seen,visible_n=vc,center_visible=center_visible,
                corner_rms=rms,center_m=distance,iou=u,eligible=bool(consistent and seen and rms<=.20))
def evalcard(q,v,card,tag=2,rotations=(EYE,EYE)):
    b=card['box'];r=card['result']
    z=label(q,v,b,tag,rotations)
    err=math.dist(truth_xy(q),[r['ex'],r['ey']]) if len(v) and r.get('ex') is not None else None
    ok=bool(r['accepted'])
    status='rejected' if not ok else 'unsupported' if not len(v) else 'hit' if err<=.500000001 else 'wrong'
    return dict(**z,error_m=err,accepted=ok,status=status,reason=r['reason'])
def qualify(z,criterion='eligible'):
    if not z['visible'] or not z['correct_type']:return False
    if criterion=='eligible':return z['eligible']
    if criterion=='strict':return z['corner_rms']<=.15
    if criterion=='loose':return z['corner_rms']<=.25
    if criterion=='overlap':return z['iou']>=.5
    raise ValueError(criterion)
