"""Cache exploratory score-vs-scale curves. These are from previously published R5 comparisons only."""
from base6 import *
from profiles6 import Profile
def gather(a,cm):
    rows1=rows(D/f'probe{cm}_{a}.csv');idx={(q['id'],int(q['dz'])):q for q in rows1}
    start=time.perf_counter();sc=[];ps=[];keys=[];trials=None
    for uid,b in clicks('old',a).items():
        if (uid,5) not in idx:continue
        p=cv.cvtColor(pic(viewpath('old',a,uid)),cv.COLOR_BGR2GRAY)
        for dz in (2,5):
            q=idx[uid,dz]
            if not q['fx0']:continue
            high=cv.cvtColor(pic(viewpath('old',a,uid,cm,dz)),cv.COLOR_BGR2GRAY)
            x=Profile(p,high,b,[float(q['fx0']),float(q['fy0'])])
            s,u=x.compute(x.steps)
            keys.append((uid,dz));sc.append(s);ps.append(u);trials=x.steps
        if len(keys)%80==0:print('profiles',a,cm,len(keys),round(time.perf_counter()-start,1),flush=True)
    np.savez(C/f'profiles{cm}_{a}.npz',keys=np.array(keys),scores=np.array(sc),parts=np.asarray(ps,dtype='float16'),trials=trials)
    print('saved',a,cm,len(keys),round(time.perf_counter()-start,2),flush=True)
def get(a,cm):
    vals=np.load(C/f'profiles{cm}_{a}.npz')
    reference={r['id']:r for r in plan('old')}
    meta=vals['keys'];ks=vals['trials']
    q=[reference[u] for u,j in meta]
    b=clicks('old',a)
    initial=np.asarray([[b[u]['u']-U,b[u]['v']-V] for u,j in meta])/F
    gt=np.asarray([[(r['gt_u']-U)*r['h'],(r['gt_v']-V)*r['h']] for r in q])/F
    true_h=np.asarray([r['h'] for r in q])
    dz=meta[:,1].astype(int)
    z=ks[None,:]*dz[:,None]/(1-ks[None,:])
    err=np.linalg.norm(initial[:,None,:]*z[:,:,None]-gt[:,None,:],axis=2)
    return meta,dz,initial,gt,err,vals['scores'],ks,vals['parts'].astype('f'),true_h
def check(a,cm):
    idx,dz,c,t,e,s,k,p,h=get(a,cm);ix=np.arange(len(idx))
    group=np.r_[s.transpose(1,0,2),[.22*s[:,1]+.2*s[:,2]+.25*s[:,3]+.15*s[:,4]+.18*s[:,6]]]
    for name,q in zip(list(Profile.names)+['blend'],group):
        best=q.argmax(1);dist=e[ix,best]
        print(a,name,'  '.join('%d median %.3f p90 %.3f max %.3f'%(sum(dist[dz==z]>.50),*np.quantile(dist[dz==z],[.5,.90,1])) for z in [2,5]))
    where=np.flatnonzero(dist>.28)
    print('>28 cm',len(where),'max list',[(str(idx[i,0]),int(dz[i]),round(dist[i],3))for i in where[:18]])
if __name__=='__main__':
    for a in sys.argv[3:] or ARMS:
        (gather if sys.argv[1]=='gather' else check)(a,int(sys.argv[2]))
