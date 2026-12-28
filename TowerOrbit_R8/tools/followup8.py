"""Rebuild the additive confirmation independently of the main ranking."""
import subprocess,sys,os,datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
P=Path(__file__).resolve().parents[1]
(P/"logs").mkdir(exist_ok=True)
def job(name,n,args):
    for c in args:
        with (P/"logs"/(name+".log")).open("a",encoding="utf8") as out:
            print(name,c,datetime.datetime.now(datetime.timezone.utc).isoformat(),flush=True)
            shell=[sys.executable,"-B","-u"]+c if c[0]!="node" else c
            subprocess.run(shell,cwd=P,env=dict(os.environ,PYTHONUTF8="1",ORBIT_WORKERS=str(n)),check=True,stdout=out,stderr=subprocess.STDOUT)
if __name__=="__main__":
    if not (P/"rules/follow8.json").exists():
        job("reserve8",1,[["node","tools/confirm8.js"],["src/follow8.py","lock"]])
    with ThreadPoolExecutor(3) as p:
        arch=p.submit(job,"offset8",4,[["src/follow8.py","offset"]])
        job("new8",5,[["node","tools/mesh.js","confirm8"],["src/cache6.py","confirm8"]])
        qa=p.submit(job,"confirm8",5,[["src/follow8.py","confirm","energy"],["tests/routebridge.py","confirm8","follow8"]])
        fit=p.submit(job,"sizeconfirm8",4,[["src/follow8.py","sizes"]])
        for future in [arch,qa,fit]:future.result()
    print("Done",flush=True)
