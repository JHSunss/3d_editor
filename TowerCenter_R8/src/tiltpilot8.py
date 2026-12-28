"""Development only. Known R7 imagery is rotated to study conditioning, not used as final evidence."""
from base8 import *
from twist8 import initial_pair,corrections,warp_raw,degrees
from turn7 import spin,rotation
from dev8 import oldfile,devposes
def generate(repeats=3,limit=72):
    out=[]
    for a in ARMS:
        rng=np.random.default_rng(815815)
        firstset=devposes('confirm')
        start=time.perf_counter()
        for j in range(limit):
            q=firstset[3*j+int(rng.integers(0,3))]
            X=pic(oldfile('confirm',a,q['id'],0));Y=pic(oldfile('confirm',a,q['id'],12))
            angle=rng.uniform(-np.pi,np.pi)
            B=rotation([1.5*math.cos(angle),1.5*math.sin(angle),0])
            twist=rotation([0.,0.,180+rng.choice([-1.,1.])*rng.uniform(.20,1.25)])
            M=B@twist
            x=spin(X,PP,F,B);y=spin(Y,PP,F,M)
            observations=initial_pair(x,y,PP,F,True,repeats)
            for cycle in range(repeats):
                row=dict(arm=a,id=q['id'],cycle=cycle+1)
                if cycle>=len(observations):
                    out.append(dict(row,valid=False));continue
                one=observations[cycle];U=one['rotation'];r,s=corrections(U)
                valid=one['support']>=50 and one['residual']<=.55 and one['amount']<=5.
                out.append(dict(row,valid=valid,observed=one['axis'],n=one['support'],residual=one['residual'],
                   err=degrees(U@B@M.T),tilt=degrees(r@B),secondary=degrees(s@M),step=one['amount']))
            if not (j+1)%24:print('pilot',a,j+1,round(time.perf_counter()-start,1),flush=True)
    table(D/'turn_development.csv',out)
    for k in range(repeats):
        for a in ('all',*ARMS):
            ls=[q for q in out if q['cycle']==k+1 and a in ('all',q['arm'])]
            es=[q['err']for q in ls if q['valid']]
            print(k+1,a,len(es),'of',len(ls),np.round(np.quantile(es,[0,.5,.9,.98,1]),4)if es else 'NA',flush=True)
if __name__=='__main__':generate()
