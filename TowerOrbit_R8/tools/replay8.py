"""Replay a released experiment. This tool neither tunes policies nor changes selection files."""
from pathlib import Path
import os,sys,subprocess,argparse
P=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser();p.add_argument("step",choices=["demo","primary","follow","anchors","control","samples","diagnosis","energy","sizes","rebuild","readback"])
    p.add_argument("--workers",type=int,default=5);p.add_argument("--source",type=Path)
    args=p.parse_args();assert 1<=args.workers<=32
    os.chdir(P);sys.path.insert(0,str(P/"src"));os.environ["ORBIT_WORKERS"]=str(args.workers)
    if args.source:os.environ["TOWERORBIT_SOURCE"]=str(args.source.resolve())
    for k in ("logs","reports","cache","results"):(P/k).mkdir(exist_ok=True)
    def cli(*a):subprocess.run(a,cwd=P,check=True)
    def py(*a):cli(sys.executable,"-B","-u","-X","utf8",*a)
    def mesh(*n):cli("node","tools/mesh.js",*n)
    if args.step=="readback":py("tests/verify_release.py","--hashes");return
    if args.step=="rebuild":py("tools/results8.py");return
    from study7 import read,RULES,CACHE,runtable,scene,geometry,panels,tasks,entries,poses_for,prepare7,results7,rows,save,OUT
    a=read(RULES/"freeze8.json")["menu"];b=read(RULES/"follow8.json")["menu"]
    if args.step=="demo":
        import json
        group="confirm8";target="N8-A4-02"
        choice=[q for q in b if q['id'] in ("A","MixU","R7U","B8U","C8U","C8K","F8U","F8K")]
        mesh(group)
        spec=entries(group)[target];task=next(q for q in tasks(group) if q["name"]==target)
        m=scene(group,target);tri=geometry(m);snap=panels(group,task,m,tri,2048,True)
        truth={(q["case"],q["plan"]):q for q in rows(OUT/"confirm8_cases.csv") if q["site"]==target}
        report=[];gap=0.
        for test in poses_for(group,m,spec,task):
            ev=prepare7(tri,snap,test,choice)
            records,_,_=results7(group,m,test,snap,ev,False,False)
            for v in records:
                prev=truth[v["case"],v["plan"]]
                for key in ["primary_reason","primary","stops","photos","complete","legacy"]:assert str(v[key])==prev[key]
                for key in ["sqrt","linear","length","G","D","shaft_min"]+[k for k in prev if k.startswith(("G_","D_"))]:
                    gap=max(gap,abs(float(prev[key])-float(v[key])))
                report.append({k:v[k] for k in ["case","plan","primary","primary_reason","G_cabinet","linear","sqrt"]})
        assert len(report)==24 and gap<1e-7
        save(CACHE/"demo8.json",dict(cases=report,largest_numeric_delta=gap))
        print("24 complete matching cases. Max numeric gap",gap)
        print(json.dumps([v for v in report if v["case"].endswith("-3")],indent=2))
    elif args.step=="primary":
        mesh("blind8","frame8","twin8","tall8")
        py("src/lock8.py","blind8","frame8","twin8","tall8")
    elif args.step=="follow":mesh("confirm8");py("src/follow8.py","confirm","energy")
    elif args.step=="anchors":
        py("src/lock8.py","original8","perturb8");py("src/follow8.py","offset")
        py("src/support8.py");py("src/margin8.py");py("src/boundaries8.py");py("src/points8.py")
        from size7 import run
        run("archive","freeze8","original8",[r["id"] for r in a if r["id"] not in ("Plus10","TiltK","PitchB8U")])
    elif args.step=="sizes":
        mesh("blind8","confirm8")
        from size7 import run
        run("blind8","freeze8","blind8",[r["id"] for r in a if r["id"] not in ("Plus10","TiltK","PitchB8U")])
        py("src/follow8.py","sizes");py("src/association8.py");py("src/association8.py","confirm8")
    elif args.step=="energy":
        py("src/lock8.py","energy");py("src/follow8.py","energy");py("src/shutter8.py");py("tools/guide8.py")
    elif args.step=="samples":
        mesh("blind8","confirm8","frame8","twin8","tall8");py("src/cache6.py","blind8","confirm8","frame8","twin8","tall8")
        py("src/repeat8.py");py("tools/order8.py")
    elif args.step=="control":
        mesh("learn7","study8","validate8");py("src/recipes8.py","base","study")
        py("src/lock8.py","validate8");py("src/ground8.py")
    elif args.step=="diagnosis":
        mesh("blind8","confirm8","frame8","twin8")
        py("src/near8.py");py("src/near8.py","--report");py("src/paired8.py");py("src/prior8.py");py("src/ground8.py");py("src/cabinet8.py")
        py("src/cache6.py","confirm8")
        from observation7 import audit
        audit("confirm8","confirm8",[q for q in b if q["id"] in ["C8U","C8K","MixU","F8U","F8K"]])
        py("src/diagnose8.py")
if __name__=="__main__":main()
