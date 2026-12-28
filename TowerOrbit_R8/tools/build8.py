"""One-file offline report and 3D laboratory for R8. No CDN or online reads."""
from pathlib import Path
import json,csv,hashlib,base64,re,sys,math
P=Path(__file__).resolve().parents[1]
def read(f):return json.loads((P/f).read_text(encoding="utf-8-sig"))
def bin64(f):return base64.b64encode((P/f).read_bytes()).decode("ascii")
def conv(x):
    if not x:return None
    if x in ("True","False"):return x=="True"
    if re.fullmatch(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?",x, re.I):
        y=float(x);return int(y) if y.is_integer() else round(y,6)
    return x
def rows(file,accept=lambda x:True):
    p=P/file
    if not p.is_file():return []
    with p.open(encoding="utf-8-sig",newline="") as s:
        return [{k:(v if k in ["part","site","unit","type","rule","name","case","family"] else conv(v)) for k,v in x.items()} for x in csv.DictReader(s) if accept(x)]
def rec(tag,accept=lambda x:True):return rows("results/"+tag+".csv",accept)
def atlas(label,items):
    source=P/"results"/(label+"_cases.csv")
    policies={};indices={x["config"]["id"]:j for j,x in enumerate(items)}
    zones=["ground","cabinet","shaft","device","support","cable","crown","graph","order","bands","box"]
    with source.open(encoding="utf-8-sig",newline="") as f:
        for x in csv.DictReader(f):
            if x["probes"]!="2048":continue
            u=x["plan"]
            if u=="R7KT":continue
            cases=policies.setdefault(u,[None]*(len(items)*3))
            j=indices[x["site"]]*3+int(x["case"].split("-")[-1])-1
            assert cases[j] is None
            reason=sum(1<<zones.index(a) for a in x["primary_reason"].split("|") if a)
            code=3 if x["primary"]=="True" else 2 if x["complete"]=="True" else 1
            cases[j]=[code,reason,round(float(x["T"]),2),round(float(x["margin"]),2),round(max(float(x["sqrt"]),float(x["linear"])),3),
                      int(x["incomplete_boxes"]),int(x["stops"]),int(x["photos"])]
    assert all(all(v is not None for v in x) for x in policies.values()),label
    return policies

def policies():
    items={}
    for bank in [read("rules/follow8.json")["menu"],read("rules/freeze8.json")["menu"],read("rules/freeze7.json")["menu"],read("rules/controls.json"),
                   read("rules/contrasts7.json")["menu"],read("rules/alloc_lock.json")["test_menu"]]:
        for rule in bank:items.setdefault(rule["id"],rule)
    return list(items.values())
def build(draft=False):
    include={"blind8":"blind8","confirm8":"confirm8","frame8":"frame8","twin8":"twin8","tall8":"tall8"}
    metrics_list=[*include,"offset8","original8","perturb8","repeat8"]
    relevant=lambda x:x["dataset"] in metrics_list
    results=rec("overview",relevant)
    have={q["dataset"] for q in results}
    if not draft:
        assert set(metrics_list)<=have,(set(metrics_list)-have)
        for s in ["size_summary","thresholds","frame_effect8","bottom8_summary","blind8_motion_summary","sampling8","adverse8","branches8","support_stability8","support_summary","common_effect8","switch8","sequence8","association_delta8","six_and_fit8","prior_effect8","endpoints_summary8","energy_clusters8"]:
            assert (P/("results/"+s+".csv")).exists(),s
    f=read("rules/freeze8.json")
    aliases={x["role"]:x["public"] for x in f["decisions"]}
    names={"C8U":"C8U · 复核通用","C8K":"C8K · 复核已知","A":"A* 现行航线","MixU":"MixU · R6 通用","MixK":"MixK · R6 已知","R7U":"R7U · 三圈通用","R7K":"R7K · 三圈已知",
           "B8U":"B8U · 预算通用","B8K":"B8K · 预算已知","Q8U":"Q8U · 质量通用","Q8K":"Q8K · 质量已知","F8U":"F8U · 四圈通用","F8K":"F8K · 四圈已知",
           "TiltU":"TiltU · 仅调底圈通用","TiltK":"TiltK · 仅调底圈已知","Plus10":"Plus10 · 第二圈加拍十张"}
    for rule in f["menu"]:
        k=rule["id"]
        if k.startswith("Pitch"):names[k]=k+" · 底圈恢复 −27°"
    inv=read("origin/inventory.json")
    sets={k:read("data/"+v+".json") for k,v in include.items() if k in have}
    cells={name:atlas(name,entries) for name,entries in sets.items()}
    metrics=dict(draft=draft,version="8",summary=results,names=names,rules=read("rules/locked.json")["rules"],policies=policies(),
       aliases=aliases,choices=f["decisions"],inventory=inv,thumbs={v["id"]:bin64("assets/"+v["id"]+".webp") for v in inv},
       frozen=f["created"],benchmark=read("rules/registration8.json"),scenes=sets,atlas=cells,
       zones=rec("by_zone",relevant),sub=rec("by_condition",relevant),
       pairs=rec("paired",lambda x:relevant(x) and x["metric"]=="primary"),
       costs=rec("paired_cost",lambda x:relevant(x) and x["reference"] in ["A","MixU","R7U"]),
       motion=rec("blind8_motion_summary"),motionC=rec("confirm8_motion_summary"),sizes=rec("size_summary"),sizepairs=rec("size_paired"),split=rec("energy_split"),
       gate=rec("thresholds",lambda x:x["dataset"]=="blind8"),branches=rec("branches8"),frames=rec("frame_effect8"),
       newrelation=rec("confirm_association_delta8"),newdelta=rec("confirm_dimensions_delta8"),recheck=read("rules/follow8.json")["created"],
       cabinet=rec("cabinet_stability8"),groundExtra=rec("ground_trade8"),limits=rec("confirm8_limits",lambda x:x["rule"]=="C8U"),
       prior8=rec("prior_effect8"),priorRisk8=rec("prior_sensitivity8"),ends8=rec("endpoints_summary8"),bands8=rec("energy_clusters8"),
       common=rec("common_effect8"),relation=rec("association_delta8"),precision=rec("six_and_fit8"),sequence=rec("sequence8"),dense=rec("support_stability8"),
       parts=rec("support_summary"),cut=rec("switch8"),
       bottom=rec("bottom8_summary"),repeat=rec("sampling8"),shifts=rec("shifts8"),
       errors=rec("adverse8",lambda x:x["control"] in ["R7U","MixU"] and x["rule"] in ("B8U","B8K","Q8U","Q8K","F8U","F8K","C8U","C8K")),
       trials=[r for r in rec("ranking8") if r["key"] in {q["key"] for q in f["decisions"]}],photos=[])
    code="\n".join((P/"src"/(n+".js")).read_text(encoding="utf8") for n in
       ["geometry","catalog","site","detail","housings","nodes","frames8","presets","validate","probes","extra_probes","sample","planner",
        "camera","rays","export","guard","order8","area","orbit6","orbit7","eval_client"])
    code+="\nglobalThis.Tower.order8data="+json.dumps(read("data/stable_order8.json"),ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")+";"
    html=(P/"app/lab.html").read_text(encoding="utf8")
    metrics["cloud"]=read("data/evidence8.json")
    payload=json.dumps(metrics,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c")
    for k,data in [("style","\n".join((P/"app"/(name+".css")).read_text(encoding="utf8") for name in ("lab","results","release"))),
           ("kernel",code),("payload",payload)]+[(tag,(P/"app"/(tag+".js")).read_text(encoding="utf8")) for tag in
              ["worker","main","editor","view","research","extra","cloud8"]]:
        needle="__"+k.upper()+"__"
        assert html.count(needle)==1 and "</script>" not in data
        html=html.replace(needle,data)
    assert not re.findall(r"__[A-Z]+[0-9]*__",html)
    f=P/("logs/draft.html" if draft else "index.html");f.write_text(html,encoding="utf8")
    print("TowerOrbit R8",len(results),len(sets),f.stat().st_size,hashlib.sha256(f.read_bytes()).hexdigest())
if __name__=="__main__":build("--draft" in sys.argv)
