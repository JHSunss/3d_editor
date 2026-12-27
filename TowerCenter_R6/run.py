"""R6 data pipeline. Verification is the default. Use a separate copy for rebuilding raw data."""
from pathlib import Path
import argparse,subprocess,sys
R=Path(__file__).resolve().parent
def go(args):
    print('>',args,flush=True)
    subprocess.run([sys.executable,'-B','-X','utf8','-u',*args.split()],check=True,cwd=R)
def aggregate():
    go('src/analyze6.py r6a test r6a')
    go('src/ablation6.py finish old test')
    go('src/shifts6.py test')
    go('src/relative6.py')
    go('src/samples6.py test')
    go('src/web6.py test')
def full():
    for d in ['TowerCenter_R3','TowerCenter_R3_GS','TowerCenter_R4','TowerCenter_R5']:
        if not (R.parent/d/'cache').is_dir():raise FileNotFoundError('The original project is required: '+d)
    steps=['archive6.py','corpus6.py prep old b f v t','corpus6.py design test','corpus6.py render test b f v t',
       'corpus6.py prep test b f v t','lock6.py r6a test','jobs6.py r6a test main,extra,light,negative r5,r6 b f v t',
       'jobs6.py r6a old main,light,negative,zero r6 b f v t','ablation6.py r6a test b f v t','ablation6.py r6a old b f v t',
       'corpus6.py audit old','corpus6.py audit test']
    for s in steps:go('src/'+s)
    aggregate()
    go('verify.py --data --full')
    go('demo.py --all')
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('mode',nargs='?',default='verify',choices=['verify','demo','full','aggregate','release'])
    m=a.parse_args().mode
    if m=='verify':go('verify.py')
    if m=='demo':go('demo.py --all')
    if m=='full':full()
    if m=='aggregate':aggregate()
    if m=='release':
        go('verify.py --data --full')
        go('demo.py --all')
        go('src/bundle6.py')
        go('verify.py')
