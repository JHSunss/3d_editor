"""Independent local replay from two captured or rendered arrays. Uses no flight-control API."""
from pathlib import Path
import math,sys,json,argparse
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'reference'),str(ROOT.parent/'TowerCenter_R3'/'.runtime')]
import numpy as np
import cv2 as cv
from final6 import locate
from r5model import locate5
cv.setNumThreads(1)
cv.ocl.setUseOpenCL(False)
def read(p):return json.loads(p.read_bytes())
def frame(p):
    a=cv.imdecode(np.fromfile(str(p),'u1'),cv.IMREAD_COLOR)
    if a is None or a.shape!=(1080,1920,3):raise ValueError(p)
    return a
def run(path,verbose=True):
    req=read(path/'input.json')
    inputs=[frame(path/'initial.jpg'),frame(path/req['second']),req['chosen'],np.array(req['principal']),req['f'],req['relative_z']]
    results={'r5':locate5(*inputs),'r6':locate(*inputs)}
    # Evaluate only AFTER both matchers have returned.
    ref=read(path/'reference.json')
    for v,a in results.items():
        r=ref[v]
        if r['accepted']!=a['accepted']:raise ValueError((path,v,'decision'))
        if v=='r6' and r['reason']!=a['reason']:raise ValueError((path,v,'reason'))
        for k in ('ratio','ex','ey'):
            if r[k] is None and k not in a:continue
            if not math.isclose(a[k],r[k],abs_tol=1.e-5,rel_tol=5.e-5):raise ValueError((path,v,k,r[k],a[k]))
        if verbose:
            print(v,'accepted' if a['accepted'] else 'rejected',a.get('reason',''))
            if 'ratio' in a:print('  Trial scale %.6f, fitted vertical distance %.3f m'%(a['ratio'],a['hat_h']))
            if a['accepted']:print('  Estimated relative center %.3f %.3f m'%(a['ex'],a['ey']))
            print('  Scoring only',r['status'],'' if r['error'] is None else '%.1f cm'%(r['error']*100))
    print('replay OK',path.name,ref['r5']['status'],'->',ref['r6']['status'])
if __name__=='__main__':
    samples=sorted(p for p in (ROOT/'samples').iterdir() if p.is_dir() and (p/'input.json').is_file())
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('number',nargs='?',choices=range(1,len(samples)+1),type=int,default=1)
    ap.add_argument('--all',action='store_true')
    args=ap.parse_args()
    if args.all:
        if len(samples)!=12:raise ValueError('Samples incomplete')
        for p in samples:run(p,False)
    else:run(samples[args.number-1])
