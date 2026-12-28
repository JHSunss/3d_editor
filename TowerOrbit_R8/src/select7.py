"""One-time shortlist and locked selection. No score of a new holdout is read here."""
from screen7 import *
from paths7 import proposal,copyrule
from menu7 import recipe_key
import datetime,collections,copy
stages=["wide","variants","focus","three","pitch"]
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def stage_data():
    library={};frames=[];src={}
    for phase in stages:
        p=read(RULES/(phase+".json"))
        files=[OUT/(phase+"_rank.csv"),OUT/(phase+"_screen.csv"),RULES/(phase+".json")]
        src[phase]=[digest(f) for f in files]
        lab=[];alias={}
        for r in p["menu"]:
            # The pilot T and the follow-up T family share some local labels.
            # Rename ALL pilot T labels on aggregation only. This does not change any station or score.
            if phase=="variants" and r["id"].startswith("T"):
                name0=r["id"]
                alias[name0]="V"+name0[1:]
                r=dict(r,id=alias[name0])
            if r["id"] in library:assert library[r["id"]]==r,(r["id"],phase)
            if r["id"] in library:continue
            library[r["id"]]=r
            if "rings7" in r and r["id"][0] in "PFDEJSWBTV" and len(r["id"])>=6 and r["id"][1] in "UK":
                lab.append(r["id"])
        df=pd.read_csv(files[1],usecols=["site","case","T","rule","mode","stops","photos","q05","q10","area","ok","margin","band","G","D"],
          dtype={"site":"category","case":"category"},encoding="utf-8-sig")
        df["site"]=df.site.astype(str);df["case"]=df.case.astype(str)
        if alias:df["rule"]=df.rule.replace(alias)
        df=df[df.rule.isin(lab+(["MixU"] if phase=="wide" else []))]
        frames.append(df)
    a=pd.concat(frames,ignore_index=True)
    assert a.groupby("rule").size().eq(120).all()
    assert a.rule.nunique()==1+888+606+1356+984+2240
    return library,a,src
def top(z,cap=None,hard=False):
    a=z
    if cap is not None:a=z[(z.largest if hard else z.cost)<=cap+1.e-9]
    if not len(a):return []
    return list(a.sort_values(["priority","cost","rule"],ascending=[False,True,True]).rule)
def shortlist():
    bank,df,src=stage_data()
    chosen={};reasons=collections.defaultdict(list);adaptive=[]
    # Restrict each rate denominator to entire layouts for the main ranking; conditional subsets are uniform by T.
    z=train_rank(df)
    z["rings"]=[len(bank[k].get("rings7",[])) for k in z.rule]
    a=train_rank(df[df["T"]<46]);b=train_rank(df[df["T"]>=46])
    z.to_csv(OUT/"development.csv",index=False,encoding="utf-8-sig")
    a.to_csv(OUT/"development_lowT.csv",index=False,encoding="utf-8-sig")
    b.to_csv(OUT/"development_highT.csv",index=False,encoding="utf-8-sig")
    def add(q,why):
        k=recipe_key(q)
        if k not in chosen:chosen[k]=q
        reasons[chosen[k]["id"]].append(why)
    for mode in ("U","K"):
        s=z[(z["mode"]==mode)&(z.rings>0)]
        for rings in (3,4):
            q=s[s.rings==rings]
            for cap in (75,80,85,89,92.18):
                for key in top(q,cap)[:1 if cap!=85 else 3]:add(bank[key],f"{rings} levels nominal {cap}")
            for key in top(q,85,True)[:1]:add(bank[key],"all development cases <=85")
            # Keep paired losses from being cancelled by unrelated gains.
            for cap in (85,92.18):
                e=q[(q.cost<=cap)&(q.rate>=float(z[z.rule=="MixU"].iloc[0].rate)-1.e-8)]
                if len(e):
                    key=e.sort_values(["lost","priority","cost","rule"],ascending=[True,False,True,True]).iloc[0].rule
                    add(bank[key],f"retention {rings}/{cap}")
        for stops in (56,64,72):
            q=s[(s.minphoto==104)&(s.minstop==stops)&(s.maxphoto==104)]
            for key in top(q,85)[:1] or top(q)[:1]:add(bank[key],"controlled exposure "+str(stops))
        # T is the only branch input. 46 m was fixed by R6 before this study.
        lo=a[(a["mode"]==mode)&(a.rule!="MixU")]
        hi=b[(b["mode"]==mode)&(b.rule!="MixU")]
        for level,(lower,higher,hard) in enumerate([(78,84,False),(83,85,False),(85,85,True),(85,85,False),(84,91,False),(91,92,False)]):
            l=top(lo,lower,hard);h=top(hi,higher,hard)
            if not l or not h:continue
            l,h=l[0],h[0]
            if l==h:add(bank[l],"shared T leader");continue
            ident="H"+mode+str(level+1)
            q=proposal(ident,bank[l]["rings7"],mode,bank[h]["rings7"],46.)
            add(q,"two T ranges")
            adaptive.append(dict(rule=ident,lo=l,hi=h,threshold=46.))
    controls=[v for v in read(RULES/"controls.json") if v["id"] in ["MixU","U20","MixK","Swap10","Plus10","N72","N64","N56","Ramp3","A"]]
    final=list(chosen.values())+controls
    assert len(set(q["id"] for q in final))==len(final)
    assert digest(DATA/"tune7.json")==read(RULES/"cohorts7.json")["groups"][1]["hash"]
    save(RULES/"short7.json",dict(created=now(),menu=final,eligible=[q["id"] for q in chosen.values()],sources=src,
        adaptive=adaptive,reasons=reasons,protocol=digest(RULES/"registration.json"),tune=digest(DATA/"tune7.json"),
        blind=digest(DATA/"blind7.json"),model=digest(ROOT/"src/paths7.py"),logic=digest(ROOT/"src/select7.py"),
        conditions="Predefined two T ranges, common sensor and motion model. Only candidate formulas chosen on learn7 enter selection. No reference or test scores used."))
    print("Distinct development templates",len(z)-1,"selected",len(chosen),"controls",len(controls),flush=True)
    print("Adaptive",adaptive,flush=True)
def valid():
    source=read(RULES/"short7.json")
    assert source["tune"]==digest(DATA/"tune7.json")
    runtable("tune7",source["menu"],"validation",units=False,bands=False)
def rank_final(df):
    ref=df[df.plan=="MixU"].set_index("case")
    ev=[]
    for name,p in df.groupby("plan"):
        r=p.set_index("case").loc[ref.index]
        assert len(r)==len(ref)
        yes=r.primary;prev=ref.primary
        whole=r.groupby("site").primary.min()
        kept=(yes&prev).sum();diff=(yes.astype(int)-prev.astype(int)).groupby(r.site).mean()
        rank=100*(.50*yes.mean()+.25*whole.mean()+.15*r.complete.mean()+.10*kept/max(prev.sum(),1))
        ev.append(dict(key=name,mode=r["mode"].iloc[0],cases=len(r),passed=int(yes.sum()),area=int(r.complete.sum()),layout_ok=int(whole.sum()),
              kept=kept,lost=(prev&~yes).sum(),gained=(yes&~prev).sum(),worst=r.groupby("site").margin.min().mean(),
              cost=max(r.sqrt.mean(),r.linear.mean()),q05=r.sqrt.mean(),q10=r.linear.mean(),hi=np.maximum(r.sqrt,r.linear).max(),
              rank=rank,stops_min=r.stops.min(),stops_max=r.stops.max(),photos_min=r.photos.min(),photos_max=r.photos.max(),
              face_ok=r.shell_frac.mean(),by_tall=r[r["T"]>=46].primary.mean(),by_low=r[r["T"]<46].primary.mean()))
    return pd.DataFrame(ev).sort_values(["rank","cost","key"],ascending=[False,True,True])
def winner(z):
    assert len(z)
    p=z[z["rank"]>=z["rank"].max()-1.-1.e-9]
    return p.sort_values(["cost","lost","worst","key"],ascending=[True,True,False,True]).iloc[0]
def freeze():
    path=RULES/"freeze7.json"
    assert not (OUT/"first_cases.csv").exists() and not (CACHE/"scores"/"first").exists(),"Test outputs exist. Do not select twice."
    short=read(RULES/"short7.json")
    assert short["logic"]==digest(ROOT/"src/select7.py") and short["model"]==digest(ROOT/"src/paths7.py")
    assert short["blind"]==digest(DATA/"blind7.json")
    rows0=pd.read_csv(OUT/"validation_cases.csv",encoding="utf-8-sig")
    assert len(rows0)==105*len(short["menu"]) and rows0.site.nunique()==35
    z=rank_final(rows0);z.to_csv(OUT/"validation_rank.csv",index=False,encoding="utf-8-sig")
    base=z[z.key=="MixU"].iloc[0]
    byname={v["id"]:v for v in short["menu"]}
    named={};assign=[];controls={}
    def designate(row,code,aim,cap):
        who=row["key"]
        if who not in named:named[who]=copyrule(byname[who],code)
        q=named[who]
        assign.append(dict(public=q["id"],role=code,candidate=who,goal=aim,limit=cap,rank_pct=row["rank"],passed=int(row.passed),
              gained=int(row.gained),lost=int(row.lost),cost=row.cost,worst_cost=row.hi,was_below_85=row.cost<=85.))
    eligible=z[z.key.isin(short["eligible"])]
    for mode in ["U","K"]:
        t=eligible[eligible["mode"]==mode]
        nominate=winner(t[t.cost<=85.])
        designate(nominate,"R7"+mode,"primary budget",85.)
        good=t[(t.q05<=base.q05+1.e-8)&(t.q10<=base.q10+1.e-8)]
        designate(winner(good),"Q7"+mode,"quality under both MixU averages",float(base.cost))
        safe=t[t.hi<=85.+1.e-9]
        if len(safe):designate(winner(safe),"Cap"+mode,"diagnostic without an over-budget validation case",85.)
    for stops in [56,64,72]:
        for mode in ("U","K"):
            c=eligible[(eligible["mode"]==mode)&(eligible.stops_min==stops)&(eligible.stops_max==stops)&(eligible.photos_min==104)&(eligible.photos_max==104)]
            if len(c):designate(winner(c),f"F{stops}{mode}","104-frame alternative",None)
    primaries=list(named.values())
    control_names=["MixU","U20","A","MixK","Swap10","Plus10","N72","N64","N56","Half","Ramp3"]
    ref={p["id"]:p for p in read(RULES/"controls.json")}
    rest=[ref[q] for q in control_names]
    # Check whether access to approximate H,h adds value with the same stops/radii.
    # A matched T-only rule replaces the vertical signal, never uses exact h even in the counterfactual.
    matches=[]
    for v in primaries:
        if v["id"] not in ("R7K","Q7K","CapK"):continue
        p=copyrule(v,v["id"]+"T",mode="U")
        for field in ("rings7","alt"):
            for b in p.get(field,[]):
                if "gh" in b:
                    b["gx"]=round(b.get("gx",0)+1.1*b.pop("gh"),12)
                if "ph" in b:b.pop("ph")
                if "bx" in b and "second" in b:b["bx"]=-.25
        matches.append(p)
    menu=rest+primaries+matches
    assert len(menu)==len(set(v["id"] for v in menu))
    save(path,dict(time=now(),program=digest(ROOT/"src/select7.py"),protocol=digest(RULES/"registration.json"),shortlist=digest(RULES/"short7.json"),
        source=digest(OUT/"validation_rank.csv"),population=digest(DATA/"blind7.json"),decision=assign,
        controls=control_names,choices=primaries,matched=matches,menu=menu,
        advisory="Test 100 fresh layouts once. Same public ID can satisfy multiple pre-registered objectives. Matched T suffix only for a prior-effect diagnosis."))
    print(z[z.key.isin(list(named.keys())+["A","MixU","Swap10"])][["key","passed","area","layout_ok","kept","lost","gained","cost","rank"]].round(2).to_string(index=False))
    print("LOCK",[(x["candidate"],x["public"]) for x in assign],flush=True)

def test():
    lock=read(RULES/"freeze7.json")
    assert lock["population"]==digest(DATA/"blind7.json")
    assert lock["source"]==digest(OUT/"validation_rank.csv")
    runtable("blind7",lock["menu"],"first",units=True,bands=True,secondary=False)
if __name__=="__main__":
    for phase in sys.argv[1:]:
        dict(shortlist=shortlist,valid=valid,freeze=freeze,test=test)[phase]()
