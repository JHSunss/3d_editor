"""Motion sensitivity for the same optical centres. No absolute energy or vehicle rating is inferred."""
from study7 import *
import pandas as pd
def fits(q):
    k=(271./70.-229./70.)/(OUTER**q-INNER**q)
    return 229./70.-k*INNER**q,k

def travel_shape(s,knee):
    # Triangular acceleration-limited profile until s=knee, then a cruise plateau.
    s=np.asarray(s,dtype=float);h=math.sqrt(knee)
    return np.where(s<=knee,np.sqrt(s),(s+knee)/(2*h))
def bounded_params(knee):
    x=travel_shape(np.array([INNER,OUTER]),knee)
    k=(271./70.-229./70.)/(x[1]-x[0])
    b=229./70.-k*x[0]
    acc=4./k**2;v=math.sqrt(acc*knee)
    assert np.allclose(x*k+b,[229./70.,271./70.])
    return b,k,acc,v
def mechanics(route):
    t=generate(route);xyz=relative_positions(t)
    move=np.diff(np.vstack([np.zeros((1,3)),xyz]),axis=0)
    return t,move,np.linalg.norm(move,axis=1)
def vertical_time(dz,acc=1.5,ascend=2.,descend=2.):
    v=np.where(dz>0,ascend,descend);z=abs(dz)
    return np.where(z<=v*v/acc,2.*np.sqrt(z/acc),v/acc+z/v)
def movement(t,move,step,case):
    q=case["q"];bound=case.get("vertical",False)
    dist=np.linalg.norm(move[:,:2],axis=1) if bound else step
    if q in (.5,1.):
        b,k=fits(q);time_x=k*dist**q
    else:
        b,k,_,_=bounded_params(q)
        time_x=k*travel_shape(dist,q)
    travel=np.maximum(time_x,vertical_time(move[:,2])) if bound else time_x
    charge=b*len(t)+case.get("rho",1.1)*np.sum(travel)
    return float(charge),travel,float(b)
@njit(cache=True)
def join_time(frompitch,topitch,up,down):
    x=topitch-frompitch
    return (abs(x)/53.)*(up if x>0. else down)
@njit(cache=True)
def schedule(t,travel,overlap,up,down,reset,kind):
    # An order swap changes no optical centre, pitch set or photo count. No last reset after the final exposure.
    n=len(t)
    costs=np.full((n,2),1.e12);parent=np.zeros((n,2),np.int32)
    dual_count=0
    for i in range(n):
        more=t[i,3]!=t[i,4]
        jmax=2 if more else 1
        for j in range(jmax):
            if kind==0 and j==1:continue
            if kind==1 and more and j!=dual_count%2:continue
            first=t[i,3+j];second=t[i,4-j]
            extra=0.
            if first!=second:extra=down if second<first else up
            if i==0:costs[i,j]=extra;continue
            for prev in range(2):
                flight=travel[i]*overlap
                residual=max(0.,join_time(t[i-1,4-prev],first,up,down)-flight) if reset else 0.
                cost=costs[i-1,prev]+residual+extra
                if cost<costs[i,j]:
                    costs[i,j]=cost;parent[i,j]=prev
        dual_count+=int(more)
    last=0 if costs[-1,0]<=costs[-1,1] else 1
    total=costs[-1,last];idx=np.zeros(n,np.int32);idx[-1]=last
    for i in range(n-1,0,-1):idx[i-1]=parent[i,idx[i]]
    return total,idx

SCENARIOS={
    "root":dict(q=.5),
    "linear":dict(q=1.),
    "linear_sync":dict(q=1.,reset=True,overlap=1.),
    "bounded_fast":dict(q=1.5,reset=True,overlap=1.,vertical=True),
    "bounded_mid":dict(q=2.5,reset=True,overlap=1.,vertical=True),
    "bounded_slow":dict(q=5.,reset=True,overlap=1.,vertical=True),
    "bounded_partial":dict(q=2.5,reset=True,overlap=.5,vertical=True),
    "bounded_separate":dict(q=2.5,reset=True,overlap=0.,vertical=True),
    "bounded_longer":dict(q=2.5,reset=True,overlap=.5,vertical=True,up=4.5,down=2.75,rho=1.25)
}
def scores(route,scenario,orders=False):
    t,v,dist=mechanics(route)
    moving,travel,b=movement(t,v,dist,scenario)
    out={"move":moving,"min_stop":b,"travel":float(travel.sum()),"max_step":dist.max(),
         "outside_intervals":int((dist>OUTER+.1).sum()),"excess_fraction":100.*dist[dist>OUTER+.1].sum()/dist.sum()}
    decisions={}
    for mode,name in enumerate(("down","reverse","optimum")):
        wait,seq=schedule(t,travel,scenario.get("overlap",1.),scenario.get("up",3.6),scenario.get("down",2.2),scenario.get("reset",False),mode)
        assert not np.any((seq==1)&(t[:,3]==t[:,4]))
        out[name]=float(wait+moving);out[name+"_up"]=int(seq.sum())
        if orders:decisions[name]=seq.tolist()
    assert out["optimum"]<=min(out["down"],out["reverse"])+1.e-7
    if orders:out["orders"]=decisions
    return out
def bounds():
    notes=[]
    for n in [56,64,68,72,76,80,82,88]:
        for count in (104,94,86):
            if count<n:continue
            for q in [.5,1.]:
                b,k=fits(q);ref=motion(REF,q)
                room=(.85*ref-b*n-2.2*(count-n))/(1.1*k)
                notes.append(dict(stops=n,photos=count,q=q,baseline=ref,b=b,k=k,
                        fixed_stop_pp=100*b/ref,extra_pp=220/ref,limit85=room,quantity="metres" if q==1 else "sum_sqrt_metres"))
    table(OUT/"budget.csv",notes)
    model=[]
    for k in (1.5,2.5,5.):
        b,w,acc,v=bounded_params(k)
        model.append(dict(knee=k,offset=b,gain=w,implied_acc_mps2=acc,implied_cap_mps=v))
    table(OUT/"shape_motion.csv",model)
    save(RULES/"movement.json",dict(version=1,scenarios=SCENARIOS,assumptions="Only two aggregate camera-interval anchors. Five control periods or accelerations are not measured vehicle specifications. The 2.2/3.6 charge is an assumed down/up second shot. Between stops a linear gimbal slew budget scales with angle/53 degrees. No motor current or shutter settling telemetry. No cost saving is booked for control changes in the headline estimates.",
     sequence="Original order vs alternating on successive two-shot stops vs a two-state dynamic program preserving the complete set of observations. Reset can overlap 100%, 50%, or 0% of leg movement. Nonzero vertical constraint uses a separate 1.5 m/s^2, 2 m/s scenario. All curves normalized by A under the same settings."))
def evaluate_cost(group,menu,label):
    control={k:scores(A,v) for k,v in SCENARIOS.items()}
    specs=entries(group);logs=[];orders=[];adv=[]
    for i,spec in enumerate(specs.values()):
        cfg=spec["config"];H=cfg["H"]
        for j,pose in enumerate(spec["poses"]):
            T=H+cfg["tip"]+pose["gap"]-pose["delta"]
            routes,info=flights(menu,T,**spec["prior"])
            key=cfg["id"]+"-"+str(j+1)
            for k,route in routes.items():
                ref=info[k]["info"]
                for case,meta in SCENARIOS.items():
                    r=scores(route,meta,orders=(i==j==0))
                    dat=dict(group=group,site=cfg["id"],case=key,plan=k,T=T,scenario=case,stops=route.count,photos=route.photos)
                    base=control[case]["down"]
                    for v in ("down","reverse","optimum"):
                        dat[v]=100*r[v]/base
                        if "orders" in r and case in ("bounded_mid","bounded_partial","bounded_separate"):
                            orders.append(dict(case=key,plan=k,scenario=case,sequence=v,flipped=[ii+1 for ii,x in enumerate(r["orders"][v]) if x]))
                    dat.update(max_step=r["max_step"],long_fraction=r["excess_fraction"],scheduling_gain=dat["down"]-dat["optimum"],optim_reversals=r["optimum_up"],
                       nominal_dwell=ref["add_time"],incremental=r["down"]-r["move"]-ref["add_time"])
                    logs.append(dat)
                    if case in ("root","linear"):
                        assert abs(dat["down"]-ref[{"root":"root_pct","linear":"linear_pct"}[case]])<1.e-8
                for q in (.5,1.):
                    dur=motion(ref,q);ref0=motion(REF,q)
                    adv.append(dict(case=key,plan=k,T=T,q=q,spare_to_85=.85*ref0-dur,spare_to_100=ref0-dur,downward=int(route.photos-route.count),
                           spare_per_shot_to85=(.85*ref0-dur)/(route.photos-route.count) if route.photos>route.count else None))
    table(OUT/(label+"_movement.csv"),logs);table(OUT/(label+"_headroom.csv"),adv)
    save(REPORT/(label+"_exposure_orders.json"),orders)
    df=pd.DataFrame(logs)
    s=df.groupby(["plan","scenario"]).agg(cases=("site","size"),scheduled=("down","mean"),alternating=("reverse","mean"),
      optimized=("optimum","mean"),mean_gain=("scheduling_gain","mean"),worst=("down","max"),p95=("down",lambda y:np.quantile(y,.95)),
      over100=("down",lambda y:int(np.sum(y>100+1.e-8))),flips=("optim_reversals","mean"),max_step=("max_step","max"),
      extra_time=("incremental","mean"),long_fraction=("long_fraction","mean")).reset_index()
    s.to_csv(OUT/(label+"_motion_summary.csv"),encoding="utf-8-sig",index=False)
    print(s[s.scenario.isin(["linear","bounded_mid","bounded_partial"])].round(2).to_string(index=False),flush=True)
if __name__=="__main__":
    bounds()
    if len(sys.argv)>1:
        name=sys.argv[1]
        evaluate_cost(sys.argv[2],read(RULES/(name+".json"))["menu"],sys.argv[3])
    else:evaluate_cost("retest",read(RULES/"controls.json"),"controls")
