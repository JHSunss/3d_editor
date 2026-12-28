"""Paired warm CPU timing, derived from the same first-stage detections.
No disk/network, stabilization wait, camera orientation correction, or human time."""
from base8 import *
from lockb8 import locked_b
from probe8 import candidates,build,estimate,evidence,measure_card
from center8 import complete,filter_pool,signals,enrich,need_search,expand
from consensus8 import revise
def main():
    locked_b()
    rng=np.random.default_rng(8282643);ls=[]
    for j in range(24):
        i=poses8('main')[9*j+int(rng.integers(0,9))]['id'];a=ARMS[j%4]
        ls.append((a,i))
    outfile=A/'timespec.json';cfg=dict(ids=ls,method=sha(ROOT/'src/benchmark8.py'),host='Intel Core i5-13500H, OpenCV one thread, CPU')
    if outfile.exists():assert read(outfile)==json.loads(json.dumps(cfg))
    else:save(outfile,cfg)
    out=[];clock=time.perf_counter
    for j,(a,i)in enumerate(ls[:1]+ls):
        ims=[pic(path8('main',a,i,t)) for t in [0,2]];x,y=ims
        t=clock();p=candidates(x);q=candidates(y);initial=build(x,p,y,q,2)['paired'];d=clock()-t
        def old():
            start=clock();estimate(x,y,initial[0],PP,F,2);return clock()-start
        def new():
            start=clock()
            z=dict(frames=[evidence(p),evidence(q)],cards=[measure_card(x,y,b,PP,F,2)for b in initial])
            h=clock()
            enrich(x,y,z);base=filter_pool(signals(z,F))
            more=expand(x,y,z,PP,F,2)if len(initial)==5 and need_search(base)and not any(v['low_margin']<0 for v in base)else []
            _,g=complete(z,more,F);outcome,repair=revise(g)
            return clock()-start,h-start,len(initial)+len(more),len(outcome)
        if j%2:r7=old();r8,all_time,count,n=new()
        else:r8,all_time,count,n=new();r7=old()
        if j==0:continue
        out.append(dict(j=j,arm=a,id=i,measured=count,displayed=n,shared=d,match_one=r7,all_first=all_time,extra_steps=r8-all_time,r7=d+r7,r8b=d+r8,delta=r8-r7))
        if j%6==0:print('timing',j,round(d+r7,3),round(d+r8,3),flush=True)
    table(D/'timing.csv',out)
    results=[]
    for key in ['shared','match_one','all_first','extra_steps','r7','r8b','delta']:
        times=[r[key]for r in out]
        results.append(dict(part=key,n=len(times),p50=quant(times),p90=quant(times,.90),low=min(times),high=max(times)))
    table(D/'timing_summary.csv',results);print('warm',results[-3:])
if __name__=='__main__':main()
