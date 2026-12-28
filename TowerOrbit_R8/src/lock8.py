"""Define the candidates, rank on validation and the known counterexample, freeze once, then evaluate."""
from short8 import *
import copy,subprocess
from concurrent.futures import ProcessPoolExecutor
def prepare():
    assert not (OUT/"val8_cases.csv").exists()
    dev=read(RULES/"dev8.json");items={q["id"]:q for q in dev["menu"]}
    qualify=[];meta=[]
    def add(rows,mode,code,source,high=None,trigger=44):
        k=code+mode+str(len(qualify)).zfill(2)
        q=proposal(k,copy.deepcopy(rows),mode,copy.deepcopy(high),trigger)
        if any(dict(p,id=k)==q for p in qualify):return
        qualify.append(q);meta.append(dict(key=k,type=code,mode=mode,source=source,threshold=trigger if high else None))
    roots=["R8U01401","P8F02050","P8F01973","R8U00146","R8U01240","R8U02256","R8U02033","R8U00286","R8K01533","R8K02986","R8K01149","R8K01782"]
    for code in roots:
        q=items[code];m=q["mode"];orig=q["rings7"]
        add(orig,m,"Fixed",code)
        b=copy.deepcopy(orig);b[-1].update(z=7.5,p=-20.)
        add(b,m,"Lift",code)
    for mode in "UK":
        for code in ["R8U01401","P8F01973","R8U00146","R8U02256","R8U01240","R8U02033"]:
            low=copy.deepcopy(items[code]["rings7"]);low[-1].update(p=-20.,z=7.5)
            if mode=="K" and code in ["R8U02033","R8U01240"]:
                code="R8K01533" if code=="R8U02033" else "R8K02986"
                low=copy.deepcopy(items[code]["rings7"]);low[-1].update(p=-20.,z=7.5)
            up=copy.deepcopy(items["R7"+mode]["rings7"]);up[-1]=bottom(28,15,7.5,-20)
            add(low,mode,"Flex",code,up,44)
            if code in ("R8U00146","R8U02256","R8U01401"):
                up[-1]=bottom(26,15,8,-22)
                add(low,mode,"Lean",code,up,42)
    support=[copyrule(items["R7"+m],"Tilt"+m) for m in "UK"]
    for q in support:q["rings7"][-1].update(p=-20.)
    pool=ctrl()+support+qualify
    measure={s:digest(OUT/(s+".csv")) for s in ["devblock8_cases","devstudy8_cases","devfit8_measurements","development8","base8_cases","basecheck8_cases","low8_rank"]}
    save(RULES/"selection8.json",dict(time=now(),menu=pool,variants=meta,evidence=measure,inputs=digest(RULES/"cohorts8.json"),
        old=digest(RULES/"registration8.json"),eligibility="No graph/order failure. Upper mean <=85 for B and <=92.15 for Q. BlockR 12 paired trials are training screens. Prefer at least MixU pass count, no more support failures, and zero loss of BlockR MixU successes, with fallback to the smallest achieved deficit.",
        order="U and K separately. Predeclared score .47 strict validation + .18 all poses + .10 validation retention of MixU + .08 validation retention of R7U + .10 BlockR full passes + .07 BlockR 20mm pilot all-fin matches at parent geometry. Penalize nominal point cost above 80 at .10 per percentage point. Tie break by validation losses, worst support, cost, rule. Hold-out dimensions are confirmatory only. Diagnostic pure four-sweep, three-sweep, and matching tilt comparisons frozen alongside.",
        reference="BlockR via existing 12 trials. No R8 score on 5406 or any final new synthetic evaluation in the selection stage."))
    print("candidates",len(qualify),len(pool),flush=True)
def validate8():
    pool=read(RULES/"selection8.json")["menu"]
    runtable("validate8",pool,"val8",units=False,bands=False)
def gate8():
    pool=read(RULES/"selection8.json")["menu"]
    runtable("archive",pool,"cal8",hi=3,units=False,bands=False)
def rank8():
    lock=read(RULES/"selection8.json")
    db=csvread("val8_cases");archive=csvread("cal8_cases");dim=csvread("devfit8_measurements")
    assert len(db)==90*len(lock["menu"]) and len(archive)==12*len(lock["menu"]) and set(archive.site)=={"BlockR"}
    pa=dim[dim.assumption=="all"].groupby("rule").pass20.mean()
    def one(d,k):return d[d.plan==k].sort_values("case").set_index("case")
    v=one(db,"MixU");r=one(db,"R7U");b=one(archive,"MixU")
    score=[]
    for meta in lock["variants"]:
        k=meta["key"];x=one(db,k);a=one(archive,k)
        assert x.index.equals(v.index) and a.index.equals(b.index)
        oldlost=(b.primary&~a.primary).sum()
        short=max(0,b.primary.sum()-a.primary.sum())+max(0,(a.G_support<80).sum()-(b.G_support<80).sum())+oldlost
        cost=max(x.sqrt.mean(),x.linear.mean());lost=(v.primary&~x.primary).sum()
        retention=(v.primary&x.primary).sum()/v.primary.sum()
        keep7=(r.primary&x.primary).sum()/r.primary.sum()
        full=x.groupby("site").primary.min().mean()
        parent=pa[meta["source"]]
        val=100*(.47*x.primary.mean()+.18*full+.10*retention+.08*keep7+.10*a.primary.mean()+.07*parent)-.1*max(0,cost-80)
        score.append(dict(**meta,rank=val,valid=x.connected.all() and x.ordered.all() and a.connected.all() and a.ordered.all(),
           passed=x.primary.sum(),retained=(x.primary&v.primary).sum(),lost=lost,retained7=(x.primary&r.primary).sum(),
           all3=round(30*full),parent_size=100*parent,cal=a.primary.sum(),lost_block=oldlost,deficit=short,cal_support=a.G_support.min(),
           upper=cost,lower=min(x.linear.mean(),x.sqrt.mean()),peak=np.maximum(x.sqrt,x.linear).max()))
    return pd.DataFrame(score).sort_values(["deficit","rank","lost","cal_support","upper","key"],ascending=[True,False,True,False,True,True])
def freeze():
    assert not (OUT/"blind8_cases.csv").exists() and not (RULES/"freeze8.json").exists()
    s=read(RULES/"selection8.json");d=rank8();write("ranking8",d)
    source={q["id"]:q for q in s["menu"]};sel=[];decisions=[]
    for mode in "UK":
        for purpose,limit in [("B",85.),("Q",92.15),("F",92.15)]:
            a=d[(d["mode"]==mode)&d.valid&(d.upper<=limit+1e-9)]
            if purpose=="F":a=a[a.type.isin(["Fixed","Lift"])]
            assert len(a), (mode,purpose)
            t=a.iloc[0];k=t.key
            existing=next((z["public"] for z in decisions if z["key"]==k),None)
            label=existing or (purpose+"8"+mode)
            if not existing:sel.append(copyrule(source[k],label))
            decisions.append(dict(role=purpose+"8"+mode,public=label,key=k,cost=t.upper,source=t.source,shortfall=int(t.deficit),passed=int(t.passed),anchor=int(t.cal)))
    menu=historical(["A","MixU","R7U","R7K","Plus10"])+[source[k] for k in ["TiltU","TiltK"]]+sel
    # Direct ablation for whether changing pitch on the selected low or upper branch affected total quality.
    for q in list(sel):
        if q["mode"]!="U" or q["id"].startswith("F"):continue
        p=copyrule(q,"Pitch"+q["id"])
        for bank in [p["rings7"]]+([p["alt"]] if "alt" in p else []):bank[-1]["p"]=-27.
        if all(dict(q0,id=p["id"])!=p for q0 in menu):menu.append(p)
    lock=dict(created=now(),source=digest(RULES/"selection8.json"),ranking=digest(OUT/"ranking8.csv"),protocol=digest(RULES/"registration8.json"),
       nuisance=digest(RULES/"perturb8.json"),methods=digest(ROOT/"src/lock8.py"),cohorts={k:digest(DATA/(k+".json")) for k in ("blind8","frame8","twin8","tall8")},
       menu=menu,decisions=decisions)
    save(RULES/"freeze8.json",lock)
    print("LOCKED",decisions,flush=True)
def run8(key):
    f=read(RULES/"freeze8.json");menu=f["menu"]
    assert f["ranking"]==digest(OUT/"ranking8.csv")
    if key in f["cohorts"]:assert digest(DATA/(key+".json"))==f["cohorts"][key]
    if key=="original8":runtable("archive",menu,key,units=True,bands=True)
    elif key=="perturb8":
        from hold8 import replay
        assert f["nuisance"]==digest(RULES/"perturb8.json")
        replay("perturb8",menu)
    elif key=="sizes":
        from size7 import run
        ids=[q["id"] for q in menu if not q["id"].startswith("Pitch") and q["id"] not in ("TiltK","Plus10")]
        run("blind8","freeze8","blind8",ids)
        run("archive","freeze8","original8",ids)
    elif key=="energy":
        from economics7 import evaluate_cost
        evaluate_cost("blind8",menu,"blind8")
    else:runtable(key,menu,key,units=True,bands=True)
if __name__=="__main__":
    for op in sys.argv[1:]:
        if op in ["prepare","validate8","gate8","freeze"]:globals()[op]()
        else:run8(op)
