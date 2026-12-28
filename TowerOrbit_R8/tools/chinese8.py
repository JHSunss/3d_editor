"""Human-readable summary tables. Values are imported from the measured rows and formula enumerations."""
from pathlib import Path
import csv,sys,math
P=Path(__file__).resolve().parents[1];R=P/"results"
def data(key):
    with (R/(key+".csv")).open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
def write(key,header,d):
    with (R/(key+".csv")).open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f);w.writerow(header);w.writerows(d)
def format2(x):return "" if x in ("",None) else round(float(x),2)
def range2(x,y):return x if x==y else x+"–"+y
def export():
    kinds={"confirm8":"补充复核","offset8":"偏心 1 m 复核","blind8":"首测","original8":"既有模型原扰动","perturb8":"既有模型混合扰动","tall8":"额外高塔","frame8":"高挂载扩展支架","twin8":"高挂载常规支架","repeat8":"首测子集加密抽样"}
    titles={"A":"原四圈 A*","MixU":"R6 通用","R7U":"R7 三圈通用","R7K":"R7 三圈已知","F8U":"固定四圈通用","F8K":"固定四圈已知",
      "B8U":"预算分段通用","B8K":"预算分段已知","C8U":"追加分段通用","C8K":"追加分段已知","TiltU":"R7 改底圈通用","TiltK":"R7 改底圈已知","Plus10":"R6 加拍十张","PitchB8U":"B8U 底圈恢复 −27°"}
    def sig(x):return x["dataset"],x["part"],x["rule"]
    summaries={sig(u):u for u in data("overview")}
    pairs={sig(u):u for u in data("paired") if u["reference"]=="MixU" and u["metric"]=="primary"}
    cost={sig(u):u for u in data("paired_cost") if u["reference"]=="MixU"}
    size={(sig(u),u["condition"]):u for u in data("size_summary") if u["kind"]=="all"}
    out=[]
    for group,label in kinds.items():
        for name in ["all","BlockR","5406"]:
            for code in ["C8U","C8K","B8U","B8K","F8U","F8K","MixU","R7U","R7K","TiltU","TiltK","Plus10","PitchB8U","A"]:
                key=group,name,code
                if key not in summaries:continue
                v=summaries[key];d=pairs.get(key,{});c=cost.get(key,{})
                s1=size.get((key,"all"),{});s2=size.get((key,"no_fin_matches"),{})
                out.append([label,"合成布局" if name=="all" else name,code,titles[code],v["sites"],v["cases"],v["pass_all"],format2(v["score"]),
                   v["robust"] if name=="all" else "",v["ground"],v["bad_support"],v["bad_cable"],v["bad_cabinet"],v["bad_crown"],
                   d.get("gain"),d.get("lost"),c.get("common"),format2(c.get("paired_saving_sqrt")),format2(c.get("paired_saving_linear")),
                   range2(v["rings_min"],v["rings_max"]),range2(v["stops_min"],v["stops_max"]),range2(v["photo_min"],v["photo_max"]),
                   format2(v["distance"]),format2(v["q05"]),format2(v["q1"]),format2(100-float(v["cost_hi"])),format2(100-float(v["cost_lo"])),
                   format2(v["worst_cost"]),v["above85"],s1.get("n"),format2(s1.get("rate20")),format2(s2.get("rate20")),format2(s1.get("rate50"))])
    write("方案对比",["组别","场景","规则","含义","布局数","工况数","严格通过","严格通过率 %","同塔三次均通过","塔下通过","支架失败","线缆失败","机柜失败","塔顶失败",
       "对 MixU 新增","对 MixU 失守","与 MixU 共同合格","共同合格比 MixU 节电 % 平方根","共同合格比 MixU 节电 % 线性","圈数","停点","照片","平均航程 m",
       "耗电 % 平方根","耗电 % 线性","相对 A* 节电下端 %","相对 A* 节电上端 %","最高单次耗电 %","高于 85% 的工况","尺寸台次","含鳍片 20mm 达标 %","无鳍片匹配 20mm 达标 %","含鳍片 50mm 达标 %"],out)
    schedule=[]
    totals={(v["plan"],v["T"]):v for v in data("guide8")}
    for r in data("turns8"):
        if r["plan"]!="C8U":continue
        t=totals["C8U",r["T"]]
        schedule.append([r["T"],t["turns"],t["stops"],t["photos"],format2(t["model_sqrt"]),format2(t["model_linear"]),r["turn"],r["n"],r["photos"],
            *[format2(r[k]) for k in ["phase_deg","step_deg","r_first_m","r_last_m","z_first_takeoff_m","z_last_takeoff_m","first_pitch_deg","second_pitch_deg"]]])
    write("C8U分圈参数",["标心 T m","总圈数","总停点","总曝光","平方根耗电 %","线性耗电 %","圈号","该圈停点","该圈曝光","首站相位 °","等角间距 °","首站半径 m","末站半径 m",
        "首站相对起飞点 m","末站相对起飞点 m","第一俯仰 °","第二俯仰 °"],schedule)
    assert len(out)==sum(k[0] in kinds for k in summaries)
    print("Chinese reports",len(out),len(schedule))
if __name__=="__main__":export()
