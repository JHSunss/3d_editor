"""Optional full-workspace raw-pixel audit of the independent second cohort.
Invoke the extracted estimator before opening any per-pair reference. Intermediate
detections, matched contours, geometry labels and station metadata are never inputs.
"""
import argparse,hashlib,json,csv,time,os,math,sys
from pathlib import Path
work=Path(__file__).resolve().parents[1]
def sha(p):
    with p.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def verify(arm,bundle):
    if arm not in ['b','f','v','t']:raise ValueError(arm)
    root=Path(bundle).resolve()
    manifest={x:h for h,x in (ln.split('  ',1)for ln in (root/'SHA256SUMS.txt').read_text(encoding='utf8').splitlines())}
    for k,h in manifest.items():
        if k.endswith('.py')and (k=='pair.py'or k.startswith('src/')):
            assert sha(root/k)==sha(work/k)==h,k
    os.environ['NUMBA_CACHE_DIR']=str(work/'cache'/('replay_jit_'+arm))
    os.environ['NUMBA_NUM_THREADS']='1'
    sys.path[:0]=[str(root),str(work.parent/'TowerCenter_R3/.runtime')]
    import pair
    from consensus8 import prepare_full
    import cv2 as cv
    import numpy as np
    assert Path(pair.__file__).resolve().parent==root
    for key in ['probe8','center8','consensus8','final6','api7','detector']:
        assert Path(sys.modules[key].__file__).resolve().is_relative_to(root/'src'),key
    lens=json.loads((root/'design/geometry.json').read_bytes())['camera']
    pp=np.array(lens[3:]);f=lens[2];out=[];start=time.perf_counter()
    hashes={s:h for h,s in (ln.split('  ',1)for ln in (root/'design/image_hashes.txt').read_text(encoding='utf8').splitlines())}
    for i in range(216):
        name=f'w8{i:03d}'
        images=[]
        for tag in [0,2]:
            p=work/'cache/views/repeat8'/arm/name/(str(tag)+'.jpg')
            assert sha(p)==hashes[p.relative_to(work).as_posix()]
            images.append(pair.load_image(p))
        options,extra,obs,spare=prepare_full(*images,pp,f,2.)
        # Only now load the result to compare against. Do not score alternatives at inference.
        ref=json.loads((work/'cache/reviewed/repeat8'/arm/(name+'.json')).read_bytes())
        ids=[c['box']['rank'] for c in options]
        assert ids==ref['menus']['r8b'],(arm,name,'order',ids,ref['menus']['r8b'])
        assert [c['box']['rank'] for c in obs['cards']]==ref['menus']['r7']
        cards=obs['cards']+spare
        assert len(cards)==len(ref['cards'])
        max_err=0.;delta=0.
        for c,m in zip(cards,ref['cards']):
            z=c['box'];w=m['box']
            delta=max(delta,max(abs(z[k]-w[k])for k in ('n','side','theta','u','v','rank','source')))
            assert delta<.0002,(arm,name,'polygon',delta)
            q=c['result']
            assert q['accepted']==m['accepted']and q['reason']==m['reason'],(name,'gate')
            if q['accepted']:
                max_err=max(max_err,math.hypot(q['ex']-m['measurement']['ex'],q['ey']-m['measurement']['ey']))
                assert max_err<.0002,(name,'coordinates',max_err)
        valid=next((ref['cards'][j-1]for j in ids if ref['cards'][j-1]['eligible']),None)
        out.append(dict(arm=arm,id=name,measured=len(cards),shown=len(ids),max_polygon_delta=delta,max_position_delta_m=max_err,
                        hit=int(valid is not None and valid['status']=='hit'),risky=int(any(ref['cards'][j-1]['status']=='wrong'for j in ids))))
        if i==0 or (i+1)%24==0:print('direct',arm,i+1,round(time.perf_counter()-start,1),flush=True)
    target=work/'logs'/('raw_replay_'+arm+'.csv')
    with target.open('w',encoding='utf-8-sig',newline='')as fp:
        w=csv.DictWriter(fp,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
    print('PASSED',arm,len(out),sum(t['measured']for t in out),max(t['max_position_delta_m']for t in out))
def combine():
    allrows=[]
    for a in ['b','f','v','t']:
        with (work/'logs'/('raw_replay_'+a+'.csv')).open(encoding='utf-8-sig')as fp:
            allrows.extend(csv.DictReader(fp))
    assert len(set((x['arm'],x['id'])for x in allrows))==len(allrows)==864
    assert sum(int(x['hit'])for x in allrows)==853 and sum(int(x['risky'])for x in allrows)==0
    with (work/'results/raw_replay.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=list(allrows[0]));w.writeheader();w.writerows(allrows)
    print('Matched order and decisions',len(allrows),'internal options',sum(int(x['measured'])for x in allrows),
           'displayed',sum(int(x['shown'])for x in allrows),'maximum coordinate change',max(float(x['max_position_delta_m'])for x in allrows))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arm',choices=['b','f','v','t','collect'])
    p.add_argument('--bundle',type=Path,default=work)
    a=p.parse_args()
    if a.arm=='collect':combine()
    else:verify(a.arm,a.bundle)
