"""R8 offline task runner. Verification never requires historic scenes. Full rendering does."""
from pathlib import Path
import subprocess,os,sys,argparse,shutil
R=Path(__file__).resolve().parent
def execute(*args):
    print('>',*args,flush=True)
    subprocess.run(args,cwd=R,check=True)
def py(file,*args):execute(sys.executable,'-B','-u','-X','utf8',file,*map(str,args))
def source(text):
    a=text.split();py('src/'+a[0]+'.py',*a[1:])
def js(file,*args):execute('node',file,*args)
def pages():
    source('book8')
    js('src/print8.cjs')
    js('src/route8.cjs')
    source('web8')
def experiments():
    needs=['BlockR_OrbitLab','TowerOrbit_R2','TowerOrbit_R5','BlockR_Final','BlockR_TowerPriors_TP1','TowerCenter_R3','TowerCenter_R3_GS',
           'TowerCenter_R4','TowerCenter_R5','TowerCenter_R6','TowerCenter_R7']
    for name in needs:
        if not (R.parent/name).is_dir():raise FileNotFoundError('Requires the original workspace, including '+name)
    source('scenes8 design')
    js('src/layouts8.cjs')
    source('planning8 turn transfer seal')
    for a in ['bf','vt']:
        source('scenes8 capture '+a);source('scenes8 detect '+a)
        source('native8 compare '+a);source('native8 draw '+a)
        source('fresh8 '+a)
    source('native8 transfer')
    source('fresh8 transfer 0 1')
    source('protocol8')
    source('review8 bfvt 0 1')
    source('attitude8 bfvt 0 1')
    source('attitude8 all 0 1 sitesame sitereverse')
    source('cross8 verify')
    source('cross8 bfvt')
    source('cross8 collect')
    source('repeat8 design')
    source('lockb8')
    source('repeat8 capture bfvt')
    source('repeat8 ready bfvt')
    source('resolve8 repeat bfvt')
    for trial in ['neighborhood8 plan','neighborhood8 0 1','votetest8 plan','votetest8 general bfvt','votetest8 local x 0 1']:
        source(trial)
    source('preview8 plan')
    source('preview8 bfvt')
    source('benchmark8')
    development()
    source('inventory8')
    collect()
def collect():
    source('resolve8 collect')
    source('resolve8 merge')
    source('neighborhood8 collect')
    source('votetest8 collect')
    source('preview8 collect')
    source('preview_art8')
    source('brief8')
    source('history8')
    source('writeup8')
    source('exhibits8')
    shutil.copyfile(R/'cache/exhibits.json',R/'report/exhibits.json')
    source('handout8');source('gallery8')
    pages()
def development():
    source('dev8 confirm bfvt 2 0 1')
    source('dev8 verify')
    source('dev8 edge_hold bfvt 2 0 1')
    source('dev8 external '+','.join('S%02d'%i for i in range(1,13))+' 2 0 1')
    source('feature8 confirm edge_hold external')
    source('measure8 confirm:all edge_hold:all external:all')
    source('join8 confirm edge_hold external')
    source('search_dev8 confirm edge_hold external')
    source('tiltpilot8')
    source('development8')
def release():
    py('verify.py','--data','--full')
    py('demo.py','--all');py('tests/local.py')
    py('tests/metrics_audit.py');py('tests/geometry.py')
    source('package8')
    py('verify.py');py('tests/portable.py')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('task',nargs='?',default='verify',choices=['verify','demo','pages','collect','full','development','release','browser'])
    task=ap.parse_args().task
    if task=='verify':py('verify.py')
    elif task=='demo':py('demo.py','--all')
    elif task=='browser':js('tests/lab.cjs');js('tests/trial.cjs')
    else:dict(pages=pages,collect=collect,full=experiments,development=development,release=release)[task]()
