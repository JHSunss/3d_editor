"""Run the predeclared R8 protocols as a dependency graph, including the pre-test freeze."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import os,sys,json,subprocess,datetime
P=Path(__file__).resolve().parents[1]
def job(name,ops,n):
    env=dict(os.environ,PYTHONUTF8="1",ORBIT_WORKERS=str(n))
    for op in ops:
        print("start",name,op,datetime.datetime.now(datetime.timezone.utc).isoformat(),flush=True)
        with (P/"logs"/(op+".log")).open("a",encoding="utf8") as file:
            subprocess.run([sys.executable,"-B","-u","src/lock8.py",op],cwd=P,env=env,stdout=file,stderr=subprocess.STDOUT,check=True)
        print("complete",name,op,flush=True)
def main():
    (P/"logs").mkdir(exist_ok=True)
    if not (P/"rules/selection8.json").exists():job("prep",["prepare"],1)
    if not (P/"rules/freeze8.json").exists():
        with ThreadPoolExecutor(2) as pool:
            x=pool.submit(job,"screen",["validate8"],6)
            y=pool.submit(job,"calibration",["gate8"],5)
            x.result();y.result()
        job("select",["freeze"],2)
    with ThreadPoolExecutor(4) as pool:
        a=pool.submit(job,"blind",["blind8","energy"],4)
        b=pool.submit(job,"archive",["original8","perturb8"],4)
        c=pool.submit(job,"guard",["frame8","twin8","tall8"],4)
        d=pool.submit(job,"dimensions",["sizes"],3)
        for f in [a,b,c,d]:f.result()
if __name__=="__main__":main()
