"""Difference-in-visibility with a common fixed target population. No replacement of the full-area assessment.
Remove all changed and new parts, retain the exact same points on unmodified parts. Use complete meshes for rays."""
from study7 import *
import pandas as pd
def match(m0,m):
    new={s:i for i,s in enumerate(m["ids"])}
    match=np.full(len(m0["ids"]),-1,dtype=int);changed=[]
    for i,key in enumerate(m0["ids"]):
        j=new[key];u,v=m0["fo"][i:i+2];x,y=m["fo"][j:j+2]
        if v-u==y-x and np.array_equal(m0["V"][m0["F"][u:v]],m["V"][m["F"][x:y]]):match[i]=j
        else:
            assert m0["kinds"][i]=="crossarm" and key.startswith("BEAM")
            changed.append(key)
    assert len(changed)>0
    return match,changed
def paired():
    lock=read(RULES/"freeze8.json");pool=[p for p in lock["menu"] if p["id"] in ["R7U","B8U","B8K","F8U","MixU"]]
    specs=entries("twin8");dest=CACHE/"paired8";dest.mkdir(exist_ok=True,parents=True)
    log=[];tick=time.monotonic()
    for j,task in enumerate(tasks("twin8")):
        key=task["name"];path=dest/(key+".csv")
        if path.exists():log.extend(rows(path));continue
        ref=scene("twin8",key);alt=scene("frame8",key)
        index,changed=match(ref,alt)
        a=load("twin8",task,ref)
        keep=(a["macro"])&(a["first"]>0)&(a["first"]<=2048)&(index[a["u"]]>=0)&np.isin(a["z"],[2,3,4,5,6])
        draw=P,N,face,z,u=tuple(np.ascontiguousarray(a[k][keep]) for k in ("P","N","face","z","u"))
        idx=index[u];newface=(alt["fo"][idx]+face-ref["fo"][u]).astype("i4")
        assert np.array_equal(alt["V"][alt["F"][newface]],ref["V"][ref["F"][face]])
        other=(P,N,newface,z,idx.astype("i4"))
        tr0=geometry(ref);tr1=geometry(alt);data=[]
        for t in poses_for("twin8",ref,specs[key],task):
            a0=prepare7(tr0,dict(draw=draw),t,pool);a1=prepare7(tr1,dict(draw=other),t,pool)
            H,t0,seq,st0,_,C=a0;J,t1,seq2,st1,_,C1=a1
            assert np.array_equal(C,C1) and np.array_equal(seq,seq2) and np.array_equal(t0,t1)
            for k,q in enumerate(pool):
                centers=seq[k];centers=centers[centers>=0]
                V0=H[:,centers]!=0;V1=J[:,centers]!=0
                for L in [2,3,4,5,6]:
                    mask=z==L;x=st0[k][mask];y=st1[k][mask]
                    v=V0[mask];w=V1[mask]
                    a,b=x>=3,y>=3;c,d=x>=4,y>=4
                    data.append(dict(site=key,case=t["case"],rule=q["id"],kit=alt["config"]["frame8"],zone=ZONES[L],
                      n=len(x),excluded_arms=len(changed),visible_before=v.sum(),visible_after=w.sum(),occluded=(v&~w).sum(),unblocked=(w&~v).sum(),
                      G_before=a.sum(),G_after=b.sum(),G_loss=(a&~b).sum(),G_gain=(b&~a).sum(),D_before=c.sum(),D_after=d.sum(),
                      D_loss=(c&~d).sum(),D_gain=(d&~c).sum()))
            del a0,a1
        table(path,data);log.extend(rows(path));print("Paired",j+1,len(log),round(time.monotonic()-tick,2),flush=True)
        del ref,alt,tr0,tr1
    assert len(log)==40*3*5*5
    table(OUT/"common_targets8.csv",log)
def summary():
    df=pd.read_csv(OUT/"common_targets8.csv")
    result=[]
    for (rule,zone),t in df.groupby(["rule","zone"]):
        u=t.sum(numeric_only=True)
        assert u.visible_before-u.visible_after==u.occluded-u.unblocked
        assert u.G_before-u.G_after==u.G_loss-u.G_gain
        assert u.D_before-u.D_after==u.D_loss-u.D_gain
        result.append(dict(rule=rule,zone=zone,total=int(u.n),rays=int(u.visible_before),blocked=int(u.occluded),new_visible=int(u.unblocked),
              blocked_pct=100*u.occluded/u.visible_before,old_G=100*u.G_before/u.n,new_G=100*u.G_after/u.n,
              net_G=100*(u.G_after-u.G_before)/u.n,lost_G=int(u.G_loss),newly_G=int(u.G_gain),worst_G=100*((t.G_after-t.G_before)/t.n).min(),
              mean_pp_G=100*((t.G_after-t.G_before)/t.n).mean(),net_D=100*(u.D_after-u.D_before)/u.n,lost_D=int(u.D_loss),newly_D=int(u.D_gain)))
    table(OUT/"common_effect8.csv",result)
    print(pd.DataFrame(result).query("rule=='B8U'").round(3).to_string(index=False),flush=True)
if __name__=="__main__":
    if not "--summary" in sys.argv:paired()
    summary()
