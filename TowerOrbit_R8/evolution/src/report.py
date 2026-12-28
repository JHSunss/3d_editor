"""Rebuild the self-contained Chinese two-page recap using only the archived studies."""
from pathlib import Path
from functools import lru_cache
import csv, json, html, math
D = Path(__file__).resolve().parents[1]
ROOT = D.parent
R = {i:ROOT/("BlockR_OrbitLab" if i==1 else f"TowerOrbit_R{i}") for i in range(1,9)}
def rel(i,p):
    q=R[i]/p
    assert q.is_file(),q
    return "../"+q.relative_to(ROOT).as_posix()
@lru_cache(None)
def data(i,p):
    with (R[i]/p).open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
def row(i,p,**cond):
    out=[a for a in data(i,p) if all(a[k]==str(v) for k,v in cond.items())]
    assert len(out)==1,(p,cond,len(out));return out[0]
def r8(view,plan,site='all'):
    return row(8,'results/overview.csv',dataset=view,rule=plan,part=site)
def num(r,k):return float(r[k])
def v2(v):return f"{float(v):.2f}"
def span(a,b):return v2(a)+"% 至 "+v2(b)+"%"
def metric(q):return span(q['cost_lo'],q['cost_hi'])
def same(k):return r8("confirm8",k)
def station(s,k):return r8("offset8",k,s)["pass_all"]
def size(k):return row(8,"results/size_summary.csv",dataset="confirm8",part="all",condition="all",kind="all",rule=k)
def paired(k,ref):
    return row(8,'results/paired.csv',dataset='confirm8',part='all',rule=k,reference=ref,metric='primary')
def check():
    # Recompute the main comparison from individual decisions, not rounded percentages.
    import statistics,collections
    for plan in ["A","MixU","R7U","B8U","C8U","C8K","F8U","F8K"]:
        g=same(plan);d=[a for a in data(8,"results/confirm8_cases.csv") if a['plan']==plan]
        assert len(d)==240 and set(collections.Counter(a["site"] for a in d).values())=={3}
        assert int(g['pass_all'])==sum(a['primary']=='True' for a in d)
        assert int(g['ground'])==sum(a['base']=='True' for a in d)
        assert abs(num(g,'cost_lo')-statistics.mean(float(a['sqrt']) for a in d))<1e-6
        assert abs(num(g,'cost_hi')-statistics.mean(float(a['linear']) for a in d))<1e-6
        for place in ("BlockR","5406"):
            u=[a for a in data(8,"results/offset8_cases.csv") if a["plan"]==plan and a["site"]==place]
            assert len(u)==24 and all(float(a['offset'])==1 for a in u)
            assert sum(a['primary']=='True' for a in u)==int(station(place,plan))
    a=same("C8U")
    assert int(a["pass_all"])==215 and int(a["ground"])==227 and int(a["robust"])==64 and int(a["above85"])==100
    assert paired("C8U","A")["lost"]=="0" and paired("C8U","A")["kept"]=="20"
    assert paired("C8U","MixU")["gain"]=='20' and paired("C8U","MixU")["lost"]=='1'
    assert [station(s,p) for s in ("BlockR","5406") for p in ("R7U","C8U")]==["0","24","11","21"]
    assert [f"{float(size(k)['rate20']):.2f}" for k in ["MixU","C8U","F8U","F8K"]]==["87.84","84.85","90.18","91.51"]
    assert [row(1,'results/guard_summary.csv',id=v)['stops'] for v in ["A","G_plus","G_min"]]==['144','127','117']
    pilots=[q for q in data(2,"results/final_summary.csv") if q["dataset"]=="all" and q["name"] not in ("A","order")]
    assert len(pilots)==14 and all(int(q["passed"])<70 for q in pilots)
    assert "5,284" in (R[2]/"研究结论.md").read_text(encoding="utf-8-sig")
    s=row(3,"native5280/route_summary.csv",route="Y85")
    assert int(s['D5280_both_pass'])==26 and int(s['D5280_cabinet_zero'])==0 and int(s['D2640_cabinet_zero'])==48
    a4=[row(4,"results/comparison.csv",eval="high",name=k) for k in ["Y85","Zonly","Zpitch","D20"]]
    assert [int(a["base"]) for a in a4]==[26,0,108,108] and int(a4[-1]["seven"])==100
    assert [int(a["photos"]) for a in a4]==[104,104,104,100]
    assert [int(row(5,"results/stability_summary.csv",group=k,plan="U20",probes="2048")["rerun"]) for k in ("holdout","detail_test","detail_new")]==[167,6,1]
    r6=row(6,"results/target_ablation.csv",rule="U20",dataset="detail_new")
    assert int(r6["macro"])==67 and int(r6["raw"])==6 and int(r6["cases"])==90
    assert row(6,"results/overview.csv",rule="MixU",dataset="test_retest",part="total",method='macro',probes=2048)["protected"]=="132"
    for group,name,part,n in (("first","R7U","all",274),("reference","R7U","BlockR",0),("mechanisms","NoDouble","all",30),("mechanisms","R7U","all",164)):
        assert int(row(7,"results/overview.csv",dataset=group,rule=name,part=part)["pass_all"])==n
    assert r8("perturb8","B8U","BlockR")["pass_all"]=="25" and r8("perturb8","F8U","BlockR")["pass_all"]=="34"
    assert r8("tall8","B8U")["pass_all"]=="78" and r8("tall8","F8U")["pass_all"]=="70"
    e=row(8,"results/confirm_energy_split.csv",reference="A",rule="C8U",q=1,sample="all")
    assert [v2(e[k]) for k in ['fixed_pp','travel_pp','extra_pp','net_pp']]==["29.66","-4.09","-10.24","15.34"]
    assert abs(num(e,'net_pp')-(100-num(same('C8U'),'cost_hi')))<1e-6
    print("Evidence checked in all eight rounds. Matched final trial and two 1 m site replays.")
def make_inputs():
    # Actual first and last stop values, equally spaced intermediate camera centres.
    out={}
    for a in data(8,"results/guide8.csv"):
        if a["plan"]!='C8U':continue
        t=float(a["T"])
        if not t.is_integer() and t!=43.9:continue
        if not 25<=t<=69:continue
        turns=[q for q in data(8,"results/turns8.csv") if q["plan"]=="C8U" and float(q["T"])==t]
        assert sum(int(q["n"]) for q in turns)==int(a["stops"]) and sum(int(q['photos']) for q in turns)==int(a['photos'])
        assert len(turns)==(3 if t>=44 else 4)
        plan=[ [int(q['n']), *[float(q[p]) for p in ("r_first_m","r_last_m","z_first_takeoff_m","z_last_takeoff_m","phase_deg","first_pitch_deg")],
            float(q["second_pitch_deg"]) if q["second_pitch_deg"] else None] for q in turns]
        # Reassemble all physical centres from the ring endpoints for an independent distance check.
        x0=y0=0.0;zold=t;s=0.0
        for n,r0,r1,z0,z1,phase,p,q in plan:
            for j in range(n):
                u=j/(n-1);r=r0+(r1-r0)*u;z=z0+(z1-z0)*u;theta=math.radians(phase)-math.tau*j/n
                x=r*math.cos(theta);y=r*math.sin(theta)
                s+=math.dist([x0,y0,zold],[x,y,z]);x0,y0,zold=x,y,z
        assert abs(s-float(a['length_m']))<1e-6,(s,a['length_m'])
        assert sum(n*(1+(p is not None)) for n,*_,p in plan)==int(a["photos"])
        out[f"{t:g}"]=[int(a["stops"]),int(a["photos"]),round(float(a["length_m"]),1),v2(a["model_sqrt"]),v2(a["model_linear"]),plan]
    assert len(out)==46
    return out
def evidence():
    k1=row(1,"results/guard_summary.csv",id="G_min")
    records=[
       ("单塔筛选","在一座塔上，哪些停点可以删？","先用 BlockR 既有的 144 个机位做遮挡检查，优先保留能看到设备背面、侧边的稀缺视角。127 站的余量更大，117 站的模拟耗电为原方案的 "+span(k1["sqrt_pct"],k1["linear_pct"])+"。","这个结果依赖该塔的设备位置和历史照片。R1 还计入了固定航段，能耗不直接与后续版本比较。","结论与边界.md","results/guard_summary.csv"),
       ("跨塔规则","怎样让同一条规则可以换塔使用？","限定同圈等角停拍，改变半径、圈高、俯仰和圈数，也试了螺线。5,284 条规则先分批筛选，只有 16 个最终模板接受完整的 70 组测试。","其中 14 条改变了观测位置或拍摄方向，每条都至少有一处未能保住旧航线的观测。只调圈序的名义节电不足 1%。","研究结论.md","results/final_summary.csv"),
       ("绝对评价","旧航线本来就漏拍，怎么办？","用 BIM 模型外露表面作为分母，分别检查站坪、机柜、塔身、设备、支架、线缆和塔顶。每个区域都要过线。","对 36 座高塔的同一批 108 个工况，Y85 按原图长边 5280 像素复评。机柜细节零分从 48 个降到 0 个，但塔下两区同时达标的仍只有 26 个。","native5280/高塔复评.md","native5280/route_summary.csv"),
       ("双高度基准","把底圈降下来，为什么还要改俯仰？","同一批高塔中，Y85 底圈随标心下降 17 米，塔下通过 26/108。改到起飞点以上 7 米却仍向下看 55° 时，通过 0/108。把俯角调浅到 20° 后，通过 108/108。","此时七区全过仅 3/108。再调整上三圈、让第三圈同站拍两个俯角，最终 D20 底圈为 7.5 米、俯角 32°，七区通过 100/108。","研究结论.md","results/comparison.csv"),
       ("模型细化","基础模型过关，真实遮挡也能过吗？","建立五类参数化塔，区分只读标心高度的通用方案和另有钢顶、粗挂高的方案。用同一批 60 座、180 个工况复算，U20 从基础模型 167 次通过降至细化模型 6 次。","新增设备、夹具和鳍片会挡住视线。按构件计分还会放大细小零件的影响，因此有必要进一步界定要交付的外形。","研究结论.md","results/stability_summary.csv"),
       ("外形与分圈","怎样保留遮挡，又不要求每片鳍片都重建？","同一批 30 座细化塔、同一条 U20 航线，按构件评价时过 1/90，按真实外露面积过 6/90，按外形面积过 67/90。所有鳍片始终参与遮挡。","这是目标定义变化。另做航线优化时，MixU 才把四圈改成 16、20、22、24 站，第三圈双拍，共 82 站、104 张。","研究结论.md","results/target_ablation.csv"),
       ("三圈试验","双拍能省下哪一圈，哪里又会漏？","R7U 将上两圈改成逐站下降、逐渐缩小半径的轨迹，中圈每站双拍。另做同条件对照，保留双拍时通过 164/180，取消后只剩 30/180。","100 座新塔首测通过 274/300，但 BlockR 原 12 个扰动全部卡在支架。约 62% 的支架漏点在上层横管与双横臂。","研究结论.md","results/overview.csv"),
       ("分段策略","什么情况下值得把第四圈加回来？","BlockR 的 36 组新扰动里，紧凑方案 B8U 通过 25 组，完整四圈 F8U 通过 34 组。另 30 座高塔上，三圈通过 78/90，固定四圈通过 70/90。","据此组合出 C8U，低标心用完整四圈，高标心沿用三圈。另用 80 座新塔单独复核。只用标心读数时通过 215/240，另加塔高和粗挂高的 C8K 通过 216/240。44 米是本轮试验分界。","研究结论.md","results/方案对比.csv")]
    return [dict(n=i,label=label,title=title,body=body,limit=limit,study=rel(i,"index.html"),note=rel(i,p),data=rel(i,q)) for i,(label,title,body,limit,p,q) in enumerate(records,1)]
def rows():
    titles={'A':'原四圈','MixU':'R6 分圈','R7U':'R7 三圈','C8U':'R8 分段','C8K':'R8 加先验','F8U':'R8 固定四圈'}
    out=[]
    for k,title in titles.items():
        r=same(k)
        label=title+('' if k=='A' else ' <span>'+k+'</span>')
        vals=[label,'100%' if k=='A' else v2(r['cost_lo'])+'% - '+v2(r['cost_hi'])+'%',r['pass_all']+' / 240',station('BlockR',k)+' / 24',station('5406',k)+' / 24',v2(size(k)['rate20'])+'%']
        out.append('<tr'+(' class="chosen"' if k=='C8U' else '')+'>'+''.join('<td>'+x+'</td>' for x in vals)+'</tr>')
    return ''.join(out)
def render():
    check()
    s=(D/'src'/'report.html').read_text(encoding='utf8')
    for key,rep in [('@@EVIDENCE@@',json.dumps(evidence(),ensure_ascii=False,separators=(',',':'))),('@@ROUTES@@',json.dumps(make_inputs(),ensure_ascii=False,separators=(',',':'))),('@@ROWS@@',rows())]:
        assert s.count(key)==1
        s=s.replace(key,rep)
    assert '@@' not in s
    (D/'index.html').write_text(s,encoding='utf8')
if __name__=='__main__':render()
