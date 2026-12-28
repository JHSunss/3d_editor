"""Sensitivity audit around the fixed T=44 m switch. No re-fitting on these cases."""
from study7 import *
from report8 import csvread,record
from paths7 import proposal
def setup():
    book=read(RULES/"freeze8.json");rules={q["id"]:q for q in book["menu"]}
    assert rules["B8U"]["rings7"]==rules["B8K"]["rings7"]
    assert all(rules["B8"+k]["alt"]==rules["Tilt"+k]["rings7"] for k in "UK")
    T=lambda v,p: v["config"]["H"]+v["config"]["tip"]+p["gap"]-p["delta"]
    eligible=[v["config"]["id"] for v in read(DATA/"blind8.json") if any(40<=T(v,p)<48 for p in v["poses"])]
    return dict(frozen=digest(RULES/"freeze8.json"),sites=eligible,menu=[proposal("FixedLow",rules["B8U"]["rings7"])],
          purpose="Evaluate constant low branch on the fixed 40<=T<48 band. Combine with already locked TiltU/TiltK outputs for perturbation. No new pitch or position or replacement policy.")
def reserve():
    f=RULES/"near8.json"
    if f.exists():assert read(f)==setup()
    else:save(f,setup())
    print("T boundary set",len(setup()["sites"]),flush=True)
def run():
    reserve();spec=setup()
    runtable("blind8",spec["menu"],"near8",units=False,bands=False,subset_names=spec["sites"])
def summary():
    ref=csvread("blind8_cases");forced=csvread("near8_cases").set_index("case");rows1=[];out=[]
    for k in "UK":
        x=ref[ref.plan=="B8"+k].set_index("case")
        y=ref[ref.plan=="Tilt"+k].set_index("case").loc[x.index]
        inside=(x["T"]>=40)&(x["T"]<48)
        low=forced.reindex(x.index)
        assert not low.loc[inside].primary.isna().any()
        high=x["T"]>=44
        agg=inside&~high
        for label,mask,data in [("low",agg,low),("high",high,y)]:
            assert (data.loc[mask].primary==x.loc[mask].primary).all()
            for col in ["sqrt","linear","G_support","D_cable","G_device","D_shaft","G_cabinet","D_crown"]:
                assert np.allclose(data.loc[mask,col],x.loc[mask,col])
        for cid,p in x[inside].iterrows():
            a=low.loc[cid];b=y.loc[cid]
            out.append(dict(mode=k,site=p.site,case=cid,T=p["T"],low_pass=a.primary,high_pass=b.primary,low_energy=a.linear,high_energy=b.linear,
                  low_fail=a.primary_reason,high_fail=b.primary_reason,low_support=a.G_support,high_support=b.G_support,low_cable=a.D_cable,high_cable=b.D_cable))
        for cutoff in [40,42,43,44,45,46,48]:
            v=x.copy()
            for col in ["primary","sqrt","linear","G_support","D_cable","G_device","D_shaft","G_cabinet","D_crown","base","shell_all","turns"]:
                for mask,source in [(inside&(x["T"]<cutoff),low),(inside&(x["T"]>=cutoff),y)]:
                    v.loc[mask,col]=source.loc[mask,col].values
            q=v.primary.astype(bool);b=x.primary
            rows1.append(dict(mode=k,threshold=cutoff,n=len(x),near=inside.sum(),moved=(v.turns!=x.turns).sum(),passed=q.sum(),all3=q.groupby(v.site).min().sum(),
                added=(q&~b).sum(),lost=(~q&b).sum(),root=v.sqrt.mean(),linear=v.linear.mean(),peak=v.linear.max(),below=(v.turns==4).sum()))
    record("switch8",rows1);record("switch_detail8",out)
if __name__=="__main__":
    if "--reserve" in sys.argv:reserve()
    elif "--report" in sys.argv:summary()
    else:run()
