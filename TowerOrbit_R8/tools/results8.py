"""Compile released tables and assemble offline app from already completed numerical stages."""
from pathlib import Path
import os,sys,subprocess
P=Path(__file__).resolve().parents[1]
if __name__=="__main__":
    actions=[["src/report8.py"],["src/diagnose8.py"],["src/near8.py","--report"],["src/margin8.py","--report"],
             ["src/association8.py"],["src/association8.py","confirm8"],["tools/guide8.py"],["tools/chinese8.py"],["tools/build8.py"]]
    for a in actions:
        print(">>>",a,flush=True)
        subprocess.run([sys.executable,"-B","-u","-X","utf8",*a],cwd=P,env=dict(os.environ,PYTHONUTF8="1"),check=True)
