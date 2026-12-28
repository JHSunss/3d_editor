"""Post-hoc pitch-only counterfactuals, with the EXACT C8U centres. No replacement of the confirmation sample or decision."""
from study7 import *
import copy, pandas as pd
def menu():
    c=next(x for x in read(RULES/"follow8.json")["menu"] if x["id"]=="C8U")
    suite=[c]
    for pitch in [0,-10]:
        for label,start,pair in [("SwapOdd",0,False),("SwapEven",1,False),("AddAll",0,True)]:
            q=copy.deepcopy(c);q["id"]=label+str(abs(pitch))
            for bank in [q["rings7"],q["alt"]]:
                r=bank[-1]
                assert r["n"]%2==0 and r["p"]==-20
                if pair:r.update(p=pitch,second=-20,every=1,start=0)
                else:r.update(p=-20,second=pitch,every=2,start=start,replace=True)
            suite.append(q)
    return suite
def run():
    chosen=menu()
    path=RULES/"pitch_limits8.json"
    record=dict(status="Exploratory only. C8 confirmation layouts were inspected before this trial. No post-test rule promotion.",
        geometry="All centres and higher exposures unchanged. Uniform bottom schedule only. Pitch swap every other exposure vs adding a second shot at all lower centres.",
        source=digest(RULES/"follow8.json"),menu=chosen)
    if path.exists():assert read(path)==record
    else:save(path,record)
    runtable("confirm8",chosen,"pitch_limits8",units=False,bands=False)
def summary():
    df=pd.read_csv(OUT/"pitch_limits8_cases.csv")
    ref=pd.read_csv(OUT/"confirm8_cases.csv");base=ref[ref.plan=="C8U"].set_index("case")
    assert len(df)==len(base)*7==1680
    out=[]
    for plan,p in df.groupby("plan",sort=False):
        p=p.set_index("case").loc[base.index]
        assert np.array_equal(p.stops,base.stops) and np.allclose(p.length,base.length)
        if plan=="C8U":
            assert np.array_equal(p.primary,base.primary)
            for k in ZONES:
                for a in ["G_","D_"]:assert np.allclose(p[a+k],base[a+k],rtol=0,atol=1.e-8)
        if not plan.startswith("AddAll"):
            assert np.allclose(p.sqrt,base.sqrt) and np.allclose(p.linear,base.linear)
        for name,scope in [("all",p.primary.notna()),("M1",p.type=="M1"),("other",p.type!="M1")]:
            a=p[scope];b=base[scope]
            def passed(v,z):return (v["G_"+z]>=80)&(v["D_"+z]>=60)
            old=passed(b,"cable");new=passed(a,"cable")
            q=dict(rule=plan,group=name,n=len(a),passed=a.primary.sum(),new=(a.primary&~b.primary).sum(),lost=(b.primary&~a.primary).sum(),
              cable_bad=(~new).sum(),cable_restored=(~old&new).sum(),cable_lost=(old&~new).sum(),cable_to_full=(~old&a.primary).sum(),
              base=a.base.sum(),base_gain=(a.base&~b.base).sum(),base_lost=(b.base&~a.base).sum(),ground_bad=(~passed(a,"ground")).sum(),
              cabinet_bad=(~passed(a,"cabinet")).sum(),support_bad=(~passed(a,"support")).sum(),graph_bad=(~a.connected).sum(),
              q05=a.sqrt.mean(),q1=a.linear.mean(),min_photos=a.photos.min(),max_photos=a.photos.max())
            out.append(q)
    table(OUT/"ground_trade8.csv",out)
    print(pd.DataFrame(out).query("group=='all'").round(2).to_string(index=False))
if __name__=="__main__":
    if "--report" not in sys.argv:run()
    summary()
