"""Common R6 data helpers. This module never goes into the image matcher."""
import os,sys,csv,json,hashlib,math,time,functools
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1]
S=ROOT.parent
R3=S/'TowerCenter_R3';R4=S/'TowerCenter_R4';G=S/'TowerCenter_R3_GS';R5=S/'TowerCenter_R5'
A=ROOT/'design';D=ROOT/'results';C=ROOT/'cache';L=ROOT/'logs'
for p in [A,D,C,L]:p.mkdir(exist_ok=True)
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
os.environ['NUMBA_NUM_THREADS']=os.environ.get('R3GS_THREADS','5')
os.environ['NUMBA_CACHE_DIR']=str(C/'jit')
sys.path[:0]=[str(R3/'.runtime'),str(ROOT/'reference')]
sys.path.extend(str(p) for p in [R5/'src',R4/'r3',R4/'src',G/'src',R3/'src'])
import cv2 as cv
import numpy as np
cv.setNumThreads(1);cv.ocl.setUseOpenCL(False)
ARMS=('b','f','v','t')
TITLES={'b':'BlockR BIM','f':'5406 BIM','v':'BlockR LeGS v1','t':'BlockR TP1'}
W,H,F,U,V=1920,1080,1350.2872727272727,962.0527272727272,536.329090909091
PP=np.array([U,V])
def utc():return datetime.now(timezone.utc).isoformat()
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
def save(p,x):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    t=p.with_suffix('.partial')
    t.write_text(json.dumps(x,ensure_ascii=False,indent=1,allow_nan=False,default=lambda o:o.tolist()),encoding='utf8')
    t.replace(p)
def table(p,data):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    ls=list(data);assert ls
    t=p.with_suffix('.writing')
    with t.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for q in ls for k in q)))
        w.writeheader();w.writerows(ls)
    t.replace(p)
def rows(p):
    with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def pic(p):
    x=cv.imdecode(np.fromfile(str(p),'u1'),cv.IMREAD_COLOR)
    if x is None:raise ValueError(p)
    return x
def put(p,img,q=94):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    ok,b=cv.imencode(p.suffix,img,[cv.IMWRITE_JPEG_QUALITY,q] if p.suffix=='.jpg' else [cv.IMWRITE_PNG_COMPRESSION,2])
    assert ok;b.tofile(str(p))
def src_hashes(fs):return {str(p.relative_to(S).as_posix()):sha(p) for p in fs}
def viewpath(part,a,i,cm=0,dz=0):
    if part=='old':
        if not dz:return R4/'cache/replicate'/('s'+a)/(i+'.jpg')
        if cm==0:return R5/'cache'/('higher_%s'%int(dz))/a/(i+'.jpg')
        assert cm==15
        if i in pilot():return R5/'cache/sensitivity'/a/i/('drift2.jpg' if dz==2 else 'drift.jpg')
        return R5/'cache/repeat_motion'/a/i/('rise%d.jpg'%dz)
    return C/'pairs'/part/a/i/('initial.jpg' if not dz else ('cm%02d_z%d.jpg'%(cm,dz)))
@functools.lru_cache(None)
def pilot():return {r['id'] for r in read(R5/'design/perturb.json')['poses']}
@functools.lru_cache(None)
def plan(part):
    if part=='old':
        shifts={q['id']:q['increments'][0] for s in ('perturb','replicate_motion') for q in read(R5/('design/'+s+'.json'))['poses']}
        data=read(R4/'design/replication.json')['poses'][:216]
        return [dict(r,dir=(np.array(shifts[r['id']])/.15).tolist(),levels=[15,0]) for r in data]
    return read(A/(part+'.json'))['poses']
@functools.lru_cache(None)
def clicks(part,a):
    if part=='old':return read(R5/'design/clicks_test.json')[a]
    return read(A/f'{part}_clicks_{a}.json')
def key(a,i,cm,dz):return '%s_%s_%02d_%d'%(a,i,cm,dz)
