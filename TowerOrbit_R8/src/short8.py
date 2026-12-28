"""Group-level candidate reduction before any held-out R8 evaluation.
BlockR is a development geometry. It is not a test tower. The 5406 replay is never read here."""
from pilot8 import *
from collections import defaultdict,Counter
import datetime
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def csvread(k):return pd.read_csv(OUT/(k+".csv"),encoding="utf-8-sig",keep_default_na=False)
def write(k,v):v.to_csv(OUT/(k+".csv"),encoding="utf-8-sig",index=False,float_format="%.10g")
stages=["pilot8","expansion8","refine8","crest8"]
def fields(q):
    return tuple((int(v['n']),v['r'],v['z'],v['p'],v.get('span',0),v.get('second',0)) for v in q['rings7'])
def pools(available=stages):
    groups=[];lookup={};sig=set()
    bases={q["id"] for q in ctrl()}
    for st in available:
        local={q["id"]:q for q in read(RULES/(st+".json"))["menu"] if q["id"] not in bases}
        ranks=csvread(st+"_rank")
        cross=csvread(st+"_archive_rank")
        assert len(ranks)==len(cross)==len(local)+len(bases)
        d=ranks.merge(cross,left_on="rule",right_on="key",validate="1:1")
        d["stage"]=st
        n=[]
        for key,q in local.items():
            assert key not in lookup
            h=json.dumps(q["rings7"],sort_keys=True)+q["mode"]
            if h in sig:continue
            sig.add(h);n.append(key);lookup[key]=q
        groups.append(d[d.rule.isin(n)])
    t=pd.concat(groups,ignore_index=True)
    t["joint"]=t.coverage-.40*t.risk+1.10*t.success+1.60*t.min_gap.clip(-6,3)-.24*(t.cost-85).clip(lower=0)
    t["sweeps"]=t.rule.map(lambda x:len(lookup[x]["rings7"]))
    t["upper"]=t.rule.map(lambda x:json.dumps(fields(lookup[x])[:2]))
    return t,lookup
def sparse(v,n,cap=1,sort="joint"):
    counter=Counter();result=[]
    for row in v.sort_values([sort,"cost","rule"],ascending=[False,True,True]).itertuples():
        if counter[row.upper]>=cap:continue
        result.append(row.rule);counter[row.upper]+=1
        if len(result)>=n:break
    return result
def sample():
    pool,lookup=pools()
    write("development8",pool.sort_values(["joint","cost"],ascending=[False,True]))
    ids=[]
    for mode in "UK":
        q=pool[(pool["mode"]==mode)&(pool.sweeps==4)&(pool.cost<=92.15)&(pool.success>=8)]
        for budget,n in [(85.,8),(87.,8),(90.,8),(92.15,6)]:
            eligible=q[q.cost<=budget]
            ids+=sparse(eligible,n)
            ids+=sparse(eligible[eligible.success>=11],3,sort="min_gap")
            ids+=sparse(eligible,2,sort="coverage")
        ids+=sparse(q[q.largest<=85.],4)
    ids+=sparse(pool[(pool.sweeps==3)&(pool.cost<=85.0)],4)
    ids=list(dict.fromkeys(ids))
    # Further physical controls with centrally mounted fully visible height rows.
    unique={q["id"]:q for q in ctrl()+[lookup[k] for k in ids]}
    data=pool[pool.rule.isin(ids)]
    print("Unique formulas",len(pool),"shortlist",len(unique),Counter(data["mode"]),flush=True)
    print(data.sort_values("joint",ascending=False)[["rule","rate","lost","cost","success","min_gap","joint"]].head().round(2).to_string(index=False))
    save(RULES/"dev8.json",dict(created=now(),program=digest(ROOT/"src/short8.py"),menu=list(unique.values()),eligible=ids,
         stages={s:[digest(RULES/(s+".json")),digest(OUT/(s+"_rank.csv")),digest(OUT/(s+"_archive_rank.csv"))] for s in stages},
         notes="Training only. BlockR full 3 by 4 poses. Synthetic study8 20 sites using 768-area draws. No hold-out scores."))
def run():
    if not (RULES/"dev8.json").exists():sample()
    x=read(RULES/"dev8.json")
    if "block" in sys.argv:runtable("archive",x["menu"],"devblock8",hi=3,units=True,bands=False)
    if "study" in sys.argv:runtable("study8",x["menu"],"devstudy8",units=False,bands=False)
if __name__=="__main__":run()
