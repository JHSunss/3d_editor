"""Independently verify thresholds, paired counts, HTML payload and released files. Python stdlib only."""
from pathlib import Path
import json,csv,hashlib,sys,math,statistics,re,collections
P=Path(__file__).resolve().parents[1]
def sha(p):
    with (P/p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def get(key):return json.loads((P/key).read_text(encoding="utf-8-sig"))
def each(name):
    with (P/"results"/(name+".csv")).open(encoding="utf-8-sig",newline="") as s:
        yield from csv.DictReader(s)
def on(b):
    assert b in ("True","False");return b=="True"
def eq(a,b,tol=1.e-6):assert abs(float(a)-float(b))<tol,(a,b)
def check():
    f=get("rules/freeze8.json")
    for k,path in {"methods":"src/lock8.py","protocol":"rules/registration8.json","nuisance":"rules/perturb8.json",
         "source":"rules/selection8.json","ranking":"results/ranking8.csv"}.items():assert f[k]==sha(path),k
    selected=get("rules/selection8.json")
    assert selected["time"]<f["created"] and selected["inputs"]==sha("rules/cohorts8.json")
    for k,p in selected["evidence"].items():assert sha("results/"+k+".csv")==p
    check={p["id"]:p for p in selected["menu"]};book={p["id"]:p for p in f["menu"]}
    for t in f["decisions"]:
        assert book[t["public"]]==dict(check[t["key"]],id=t["public"])
    assert book["B8U"]["trigger"]==book["B8K"]["trigger"]==44
    assert book["B8U"]["rings7"]==book["B8K"]["rings7"]
    assert all(book["B8"+k]["alt"]==book["Tilt"+k]["rings7"] for k in "UK")
    assert all(f["cohorts"][k]==sha("data/"+k+".json") for k in f["cohorts"])
    add=get("rules/follow8.json")
    assert add["created"]>f["created"] and add["reference"]==sha("rules/freeze8.json")
    assert add["nuisance"]==sha("rules/offset8.json") and add["cohort"]==sha("data/confirm8.json")
    extra_book={q["id"]:q for q in add["menu"]}
    for key in "UK":
        assert extra_book["C8"+key]["rings7"]==book["F8U"]["rings7"]
        assert extra_book["C8"+key]["alt"]==book["B8"+key]["alt"] and extra_book["C8"+key]["trigger"]==44
    seen=set();ids=set();draws=set()
    for entry in get("rules/cohorts8.json")["groups"]+get("rules/confirm_cohort8.json")["groups"]:
        path="data/"+entry["key"]+".json";d=get(path)
        assert entry["hash"]==sha(path) and len(d)==entry["layouts"]
        for v in d:
            sites=v["config"];seed=sites["seed"]
            assert seed not in seen and sites["id"] not in ids and v["areaSeed"] not in draws
            seen.add(seed);ids.add(sites["id"]);draws.add(v["areaSeed"])
            assert len(v["poses"])==3
    assert len(seen)==300
    for k in ["learn7","tune7","blind7","check7","tall7"]:assert seen.isdisjoint(q['config']['seed'] for q in get("data/"+k+".json"))
    extras=get("reports/structure8.json");assert len(extras)==40 and all(q["valid"] for q in extras)
    assert sum(q["extended"] for q in extras)==328 and sum(q["spare"] for q in extras)==121
    zones="ground cabinet shaft device support cable crown".split()
    summaries={(r["dataset"],r["part"],r["rule"]):r for r in each("overview")}
    combos={(r["dataset"],r["part"],r["rule"]):r for r in each("paired") if r["metric"]=="primary" and r["reference"]=="MixU"}
    counts={};read=[];checkatlas={}
    expected={"confirm8":2880,"offset8":576,"blind8":3600,"frame8":1440,"twin8":1440,"tall8":1080,"original8":288,"perturb8":864,
              "repeat8":1080,"val8":4500,"cal8":600,"devblock8":1008,"devstudy8":5040,"base8":5160,"basecheck8":2580}
    origin={}
    with (P/"origin/R7_reference_cases.csv").open(encoding="utf-8-sig",newline="") as a:
        for old in csv.DictReader(a):origin[old["case"],old["plan"]]=old
    identical=0
    for key,n in expected.items():
        cell=collections.defaultdict(dict);tokens=set();ordinal=0
        for r in each(key+"_cases"):
            ordinal+=1
            ix=r["site"],r["case"],r["plan"],r["probes"]
            assert ix not in tokens;tokens.add(ix)
            numeric=[float(r[v+"_"+k]) for v in ("G","D") for k in zones]
            assert all(0<=x<=100+1.e-8 and math.isfinite(x) for x in numeric)
            assert all(a+1.e-8>=b for a,b in zip(numeric[:7],numeric[7:]))
            area=(min(numeric[:7])>=80 and min(numeric[7:])>=60 and on(r["ordered"]) and on(r["connected"]) and int(r["shaft_blind"])==0)
            strict=(area and int(r["shaft_sparse"])==0 and float(r["shaft_min"])>=60)
            primary=(strict and int(r["complete_boxes"])==int(r["boxes"]))
            legacy=(strict and int(r["raw_full_boxes"])==int(r["boxes"]))
            assert [area,strict,primary,legacy]==[on(r[k]) for k in ("complete","strict","primary","legacy")],ix
            assert primary==on(r["shape_all"])==bool(not r["primary_reason"])
            if r["plan"]=="A":eq(r["sqrt"],100);eq(r["linear"],100)
            if r["plan"] in ("R7U","R7K"):assert (int(r["stops"]),int(r["photos"]))==(74,102)
            if r["plan"] in ("B8U","B8K","PitchB8U"):
                assert (int(r["turns"]),int(r["stops"]),int(r["photos"]))==((4,76,96) if float(r["T"])<44 else (3,74,102)),ix
            if r["plan"] in ("C8U","C8K"):
                assert (int(r["turns"]),int(r["stops"]),int(r["photos"]))==((4,82,104) if float(r["T"])<44 else (3,74,102)),ix
            if key=="original8" and r["plan"] in ["A","MixU","Plus10","R7U","R7K"]:
                old=origin[r["case"],r["plan"]];identical+=1
                for col in ["sqrt","linear","length","shaft_min","G","D"]+[t+"_"+z for t in ("G","D") for z in zones]:eq(old[col],r[col],1e-8)
                assert old["primary"]==r["primary"]
            if r["probes"]!="2048":continue
            u=r["plan"];site=r["site"];part=site if key in ("original8","perturb8","cal8","devblock8","offset8") else "all"
            cell[part,u][site,r["case"]]=(area,strict,primary,legacy,float(r["sqrt"]),float(r["linear"]))
        assert ordinal==n,(key,ordinal,n)
        counts[key]=ordinal
        for (part,u),values in cell.items():
            ref=summaries[key,part,u]
            assert len(values)==int(ref["cases"])
            group=collections.defaultdict(list)
            for (s,c),v in values.items():group[s].append(v[2])
            eq(len(group),ref["sites"]);eq(sum(all(x) for x in group.values()),ref["robust"])
            for i,k in enumerate(["area","band","pass_all","legacy"]):eq(sum(t[i] for t in values.values()),ref[k])
            for i,k in [(4,"q05"),(5,"q1")]:eq(statistics.mean(t[i] for t in values.values()),ref[k])
            if (key,part,u) in combos:
                base=cell[part,"MixU"];assert values.keys()==base.keys()
                p=combos[key,part,u]
                eq(sum(v[2] and not base[a][2] for a,v in values.items()),p["gain"])
                eq(sum(not v[2] and base[a][2] for a,v in values.items()),p["lost"])
        if key in ("blind8","confirm8","frame8","twin8","tall8"):checkatlas[key]=cell
        if key in ("blind8","confirm8","frame8","twin8","tall8"):
            for i,x in cell["all","B8U"].items():
                k=cell["all","B8K"][i];t=cell["all","TiltU"][i];u=cell["all","TiltK"][i]
                assert x==k or (x==t and k==u)
                if key=="confirm8":
                    row=cell["all","C8U"][i];other=cell["all","C8K"][i]
                    assert (row==other==cell["all","F8U"][i]) or (row==t and other==u)
    assert identical==120
    html=(P/"index.html").read_text(encoding="utf8")
    payload=json.loads(html.split('<script id="payload" type="application/json">')[1].split('</script>')[0])
    assert not payload["draft"] and payload["version"]=="8"
    assert all(("__"+tag+"__") not in html for tag in ["STYLE","KERNEL","RESEARCH","WORKER","MAIN","EDITOR","VIEW","EXTRA","CLOUD8"])
    assert not re.search(r'<(?:script|link|img)[^>]*(?:href|src)="https?://',html)
    atlas=0
    for key,rows in checkatlas.items():
        order=[(r["config"]["id"],r["config"]["id"]+"-"+str(j)) for r in payload["scenes"][key] for j in [1,2,3]]
        for k,a in payload["atlas"][key].items():
            matches=rows["all",k];assert len(matches)==len(order)==len(a)
            for i,loc in enumerate(order):
                value=matches[loc];assert a[i][0]==(3 if value[2] else (2 if value[0] else 1))
                eq(a[i][4],max(value[-2:]),.00051);atlas+=1
    assert len(payload["split"])>0 and len(payload["repeat"])==12 and len(payload["gate"])==84
    for name in ("blind8_freeze8","frame8_freeze8","validate8_selection8","confirm8_follow8"):
        t=get("reports/"+name+"_bridge.json")
        assert max(t["max_numeric_gap"].values())<1.e-7
    browser=get("reports/browser.json");replays=get("reports/browser_replay.json")
    assert len(browser)>=6 and all(q["ok"] and not q["external"] and not q["errors"] for q in browser)
    assert len(replays)>=10
    for row in each("energy_split"):eq(float(row["fixed_pp"])+float(row["travel_pp"])+float(row["extra_pp"]),row["net_pp"])
    assert len(get("reports/exchange.json"))==14
    assert len(payload["bottom"])==43 and len(payload["cut"])==14
    for q in each("frame_effect8"):eq(q["max_energy_gap"],0)
    assert len(payload["frames"])==48
    assert len(list(each("方案对比")))==138 and len(list(each("C8U分圈参数")))==179
    assert len(payload["cabinet"])==10 and len(list(each("cabinet_redraw8")))==120
    assert len(payload["groundExtra"])==21 and len(payload["limits"])==31
    assert len(list(each("pitch_limits8_cases")))==1680
    assert len(payload["prior8"])==14 and len(payload["ends8"])==72
    assert len(list(each("endpoints8")))==1728
    assert len(list(each("blind8_prior_stress")))==1190 and len(list(each("confirm8_prior_stress")))==980
    assert len(list(each("fleet8")))==404
    assert len(payload["motion"])==len(payload["motionC"])==108
    assert len(payload["cloud"]["cases"])==72 and len(payload["cloud"]["draws"])==6
    assert len(payload["common"])==25 and len(payload["dense"])==48
    assert len(payload["relation"])>0 and len(payload["newrelation"])>0
    orders=get("reports/browser_triangles8.json")
    assert len(orders)==290 and all(q["match"] and q["draw_match"] for q in orders)
    checks=list(each("point_check8"));assert len(checks)==432 and all(int(q["no_G"])==int(q["outside_frame"])+int(q["fixed_position_limit"]) for q in checks)
    assert len(list(each("near8_cases")))==105
    assert len(list(each("common_targets8")))==3000
    assert all(not int(x["new_visible"]) for x in each("common_effect8"))
    for p in ("blind8","confirm8","original8"):
        proof=get("reports/"+p+"_triangulation.json")
        assert all(q["max_um"]<1 for q in proof)
    assert len(payload["scenes"])==5 and atlas==10440
    for q in each("switch8"):
        if q["threshold"]=="44":
            assert int(q["lost"])==int(q["added"])==0
            eq(q["passed"],summaries[("blind8","all","B8"+q["mode"])]["pass_all"])
    sizes=list(each("size_summary"));assert all(int(x["within10"])<=int(x["within20"])<=int(x["within50"])<=int(x["recovered"])<=int(x["n"]) for x in sizes)
    return dict(passed=True,unique_layouts=len(ids),mesh_versions=len(orders),sample_faces=sum(q["samples"] for q in orders),historical_matches=identical,frozen_rules=len(f["menu"]),observed=counts,rows=sum(counts.values()),atlas=atlas,
        summaries=len(summaries),verified_sizes=len(sizes),browser_cases=len(replays),browser_widths=[q["width"] for q in browser],html=sha("index.html"))
def hashes():
    n=0
    for line in (P/"SHA256SUMS.txt").read_text().splitlines():
        h,f=line.split("  ",1);assert (P/f).resolve().is_relative_to(P.resolve())
        assert sha(f)==h,f;n+=1
    return n
if __name__=="__main__":
    if not __debug__:raise SystemExit("Use without -O")
    audit=check()
    if "--save" in sys.argv:(P/"reports/release_audit.json").write_text(json.dumps(audit,indent=2),encoding="utf8")
    if "--hashes" in sys.argv:audit["hash_count"]=hashes()
    print(json.dumps(audit))
