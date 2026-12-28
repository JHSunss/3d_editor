"""I/O for R8 research only. Inference is isolated in center8 and its dependencies."""
import os,sys,math,csv,json,time,hashlib,functools
from collections import Counter,defaultdict
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
P=ROOT.parent
R3=P/'TowerCenter_R3';R4=P/'TowerCenter_R4';R5=P/'TowerCenter_R5';R6=P/'TowerCenter_R6';R7=P/'TowerCenter_R7'
BL=ROOT/'src/baseline';A=ROOT/'design';C=ROOT/'cache';D=ROOT/'results';L=ROOT/'logs'
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
os.environ['NUMBA_NUM_THREADS']=os.environ.get('R3GS_THREADS','4')
os.environ['NUMBA_CACHE_DIR']=str(C/'jit')
sys.path[:0]=[str(R3/'.runtime'),str(BL),str(BL/'r6'),str(BL/'legacy'),str(BL/'contrast')]
import cv2 as cv
import numpy as np
cv.setNumThreads(1);cv.ocl.setUseOpenCL(False)
def sim_path():
    for k in (R5/'src',R4/'r3',R4/'src',P/'TowerCenter_R3_GS/src',R3/'src'):
        if str(k) not in sys.path:sys.path.append(str(k))
def utc():return datetime.now(timezone.utc).isoformat()
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
def codehash(keys):return {str(Path(x).relative_to(ROOT).as_posix()):sha(x) for x in keys}
def save(p,z):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    t=p.with_suffix('.writing')
    t.write_text(json.dumps(z,ensure_ascii=False,indent=1,allow_nan=False,default=lambda v:v.tolist()),encoding='utf-8')
    t.replace(p)
def check(path):
    d=read(path)
    for k,h in d['sources'].items():
        if sha(ROOT/k)!=h:raise RuntimeError('Locked experiment changed: '+k)
    return d
def table(p,ls):
    ls=list(ls);assert ls
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    t=p.with_suffix('.writing')
    with t.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for q in ls for k in q)));w.writeheader();w.writerows(ls)
    t.replace(p)
def rows(p):
    with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def pic(p):
    im=cv.imdecode(np.fromfile(str(p),'u1'),cv.IMREAD_COLOR|cv.IMREAD_IGNORE_ORIENTATION)
    if im is None:raise ValueError(p)
    return im
def put(p,im,q=93):
    p=Path(p);p.parent.mkdir(exist_ok=True,parents=True)
    ok,encoded=cv.imencode(p.suffix,im,[cv.IMWRITE_JPEG_QUALITY,q] if p.suffix=='.jpg' else [cv.IMWRITE_PNG_COMPRESSION,2])
    if not ok:raise ValueError(p)
    t=p.with_suffix('.building');encoded.tofile(str(t));t.replace(p)
def quant(v,p=.5):return float(np.quantile(v,p)) if len(v) else None
def pct(x,n):return 100*x/n if n else None
G=read(A/'geometry.json')
W,H,F,U,V=G['camera'];PP=np.array([U,V])
ARMS=('b','f','v','t')
LABELS={'b':'BlockR BIM','f':'5406 BIM','v':'BlockR LeGS v1','t':'BlockR TP1'}
def verts(a):return G['models']['f' if a=='f' else 'b']['relative_vertices']
def legacy_ok():
    d={k:h for h,k in (l.split('  ',1)for l in (A/'R7_MANIFEST.txt').read_text(encoding='utf8').splitlines())}
    src=list(BL.rglob('*.py'));assert len(src)==36
    for p in src:assert sha(p)==d['src/'+p.relative_to(BL).as_posix()],p
    assert sha(A/'geometry.json')==d['design/geometry.json']
    return d
@functools.lru_cache(None)
def poses8(name):return read(A/(name+'.json'))['poses']
def path8(split,a,uid,tag=0):return C/'views'/split/a/uid/(str(tag)+'.jpg')
def features8(split,a,uid,tag=0):return C/'detected'/split/a/(uid+'_'+str(tag)+'.npy')
def truth_xy(q):return (np.array([q['gt_u'],q['gt_v']])-PP)*q['h']/F
def actual(q,tag):return q['shift_aux'] if tag==12 else (q['shift'] if tag else [0.,0.])
def dz8(tag):return 2 if tag==12 else tag
