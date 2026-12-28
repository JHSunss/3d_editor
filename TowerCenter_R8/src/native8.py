"""Calibrated 3-D rendering of tilted native views, not tilting the resulting raster.
Only the background outside the modelled lot is a planar photograph. The yard
texture is ray-cast; the BIM mesh has a 2x supersampled perspective depth buffer.
"""
from base8 import *
from numba import njit
from turn7 import matrix,rotation
def axes(q):
    a=math.radians(q['yaw']);c=math.cos(a);s=math.sin(a)
    return np.array([[c,s,0.],[s,-c,0.],[0.,0.,-1.]])
def pose(q,up):
    move=np.array(q['shift']) if up else np.zeros(2)
    B=axes(q)
    d=np.array([q['dx'],q['dy'],q['h']+up])+B.T@np.r_[move,0.]
    return B,d,move
def own_background(scene,q,z,up,rot,move):
    if not up and np.allclose(rot,np.eye(3)):return scene
    a=z+q['h']
    K=matrix(PP,F)
    # Plane-induced projection in the original horizontal camera frame.
    T=np.array([[a,0.,-move[0]],[0.,a,-move[1]],[0.,0.,a+up]])
    return cv.warpPerspective(scene,K@rot@T@np.linalg.inv(K),(W,H),
        flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
@njit(cache=True,nogil=True)
def project8(v,center,Q,f,cx,cy):
    p=np.empty_like(v)
    for k in range(len(v)):
        x,y,z=v[k,0]-center[0],v[k,1]-center[1],v[k,2]-center[2]
        r=Q[0,0]*x+Q[0,1]*y+Q[0,2]*z
        s=Q[1,0]*x+Q[1,1]*y+Q[1,2]*z
        w=Q[2,0]*x+Q[2,1]*y+Q[2,2]*z
        if w<=.01:raise ValueError('geometry not in front of camera')
        t=1./w
        p[k,0]=cx+f*r*t;p[k,1]=cy+f*s*t;p[k,2]=t
    return p
@njit(cache=True,nogil=True)
def blend8(ids,g,colors,bg,texture,slab,tx0,ty0,tw,th,cam,Q,f,cx,cy,h0):
    out=np.empty_like(bg)
    for y in range(bg.shape[0]):
        v=(y-cy)/f
        for x in range(bg.shape[1]):
            u=(x-cx)/f
            blue=0;green=0;red=0
            for iy in range(2):
                for ix in range(2):
                    slot=ids[2*y+iy,2*x+ix]
                    if slot<0:
                        blue+=bg[y,x,0];green+=bg[y,x,1];red+=bg[y,x,2]
                    elif g[slot]==slab:
                        # Q maps a world displacement to camera axes. Q^T maps a ray back.
                        a=Q[0,0]*u+Q[1,0]*v+Q[2,0]
                        b=Q[0,1]*u+Q[1,1]*v+Q[2,1]
                        c=Q[0,2]*u+Q[1,2]*v+Q[2,2]
                        dist=(h0-cam[2])/c
                        i=min(texture.shape[1]-1,max(0,int((cam[0]+a*dist-tx0)*tw)))
                        j=min(texture.shape[0]-1,max(0,int((ty0-cam[1]-b*dist)*th)))
                        blue+=texture[j,i,0];green+=texture[j,i,1];red+=texture[j,i,2]
                    else:
                        blue+=colors[slot,0];green+=colors[slot,1];red+=colors[slot,2]
            out[y,x,0]=(blue+2)//4;out[y,x,1]=(green+2)//4;out[y,x,2]=(red+2)//4
    return out
def mesh_frame(mesh,base,ground_z,scene,q,up,rot):
    from raster import depth
    B,d,move=pose(q,up);Q=rot@B
    v,faces,g,shades,texture,floor,_=mesh
    projected=project8(v,d,Q,F*2,(U+.5)*2-.5,(V+.5)*2-.5)
    z,ids=depth(projected,faces,W*2,H*2);del z,projected
    bg=own_background(scene,q,base,up,rot,move)
    return blend8(ids,g,shades[q['light']],bg,texture,*floor,d,Q,F,U,V,ground_z)
def gs_frame(engine,q,up,rot):
    from shared import camera
    B,d,move=pose(q,up)
    loc,R,K=camera(dict(q,dx=d[0],dy=d[1],h=d[2]))
    if np.max(abs(np.asarray(K)-np.array([W,H,F,F,U,V])))>1.e-4:raise ValueError(K)
    im,_,_=engine.splat.render(loc,rot@R,K,vertical=False)
    return im
def rotations(q):
    B=rotation(q['mount']);J=rotation(q['jitter'])
    Y=rotation([0.,0.,q['yaw_error']]);Z=rotation([0.,0.,180.])@Y
    return {'lower':B,'same':J@B@Y,'return':J@B@Z,'world':J@Z@B,'stable':B@Z}
def background(q):
    import render as rnd
    from simulator import patch
    rnd.load_bg=patch
    return rnd.context(q,np.random.default_rng(q['seed']))
def frame_path(group,code,i,key):
    return C/'native'/group/code/i/(key+'.jpg')
def draw_set(engine,mesh,base,ground,group,a,q,frames):
    from simulator import photometry
    is_gs=engine is not None and engine.splat is not None
    bg=None if is_gs else background(q)
    for key,up,rot in frames:
        p=frame_path(group,a,q['id'],key)
        if p.exists():continue
        if is_gs:im=gs_frame(engine,q,up,rot)
        else:im=mesh_frame(mesh,base,ground,bg,q,up,rot)
        im,quality=photometry(im,q,150 if up else 0)
        put(p,im,quality)
def load_dependencies():
    sim_path()
    from simulator import Simulator
    return Simulator
def simulate(arms):
    check(A/'native_protocol.json')
    sim=load_dependencies()
    for a in arms:
        start=time.perf_counter();engine=sim(a)
        mesh=engine.bim if engine.splat is None else None
        for j,q in enumerate(poses8('turn'),1):
            frames=[(key,0 if key=='lower' else 2,angle)for key,angle in rotations(q).items()]
            draw_set(engine,mesh,engine.steel,mesh[-1] if mesh else None,'turn',a,q,frames)
            if j%12==0 or j==1:print('turn',a,j,round(time.perf_counter()-start,1),flush=True)
        engine.close();del engine,mesh
def ext_import():
    sim_path()
    if str(R7/'src') not in sys.path:sys.path.append(str(R7/'src'))
    import external7
    external7.O=C/'layouts'
    return external7
def draw_external(lane=0,lanes=1):
    check(A/'native_protocol.json');ext=ext_import()
    data=read(A/'transfer.json');s=time.perf_counter()
    for j,(code,ls) in enumerate(data['groups'].items()):
        if j%lanes!=lane:continue
        for coat in ('red','zinc'):
            sub=[r for r in ls if r['coat']==coat];mesh=ext.mesh(code,coat)
            for q in sub:
                frames=[('base',0,np.eye(3)),('up',2,np.eye(3))]
                if q['turn']:
                    vv=rotations(q)
                    frames.extend((key,0 if key=='lower'else 2,vv[key])for key in ('lower','same','return'))
                draw_set(None,mesh,mesh[-1],-mesh[-1],'transfer',code,q,frames)
            del mesh
        if j%5==0 or j//lanes==0:print('cross',code,j,round(time.perf_counter()-s,1),flush=True)
def calibration(a):
    sim=load_dependencies();engine=sim(a)
    q=poses8('turn')[0]
    from simulator import photometry
    out=[]
    for up in (0,2):
        mesh=engine.bim if engine.splat is None else None
        im=mesh_frame(mesh,engine.steel,mesh[-1],background(q),q,up,np.eye(3)) if mesh else gs_frame(engine,q,up,np.eye(3))
        obs,quality=photometry(im,q,150 if up else 0)
        orig,qual=engine.create(q,q['shift'] if up else [0.,0.],up,150 if up else 0)
        diff=abs(obs.astype('i2')-orig)
        assert qual==quality
        out.append(dict(arm=a,rise=up,mae=diff.mean(),p99=np.quantile(diff,.99),above5=(diff>5).mean()))
        print(out[-1],flush=True)
    engine.close()
    save(A/('native_identity_'+a+'.json'),out)
if __name__=='__main__':
    if sys.argv[1]=='draw':simulate(sys.argv[2])
    if sys.argv[1]=='transfer':draw_external(*map(int,sys.argv[2:]))
    if sys.argv[1]=='compare':
        for a in sys.argv[2]:calibration(a)
