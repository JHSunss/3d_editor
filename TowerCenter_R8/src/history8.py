"""Identify historical artifacts by content, retain small original source tables.
This reconstructs historical denominators, not a pooled version score."""
from pathlib import Path
import csv,json,hashlib,shutil
ROOT=Path(__file__).resolve().parents[1];E=ROOT/'evidence';D=ROOT/'results'
NAMES={'R1':'BlockR_OrbitLab','R2':'TowerOrbit_R2','R3':'TowerCenter_R3','R3GS':'TowerCenter_R3_GS',
       'R4':'TowerCenter_R4','R5':'TowerCenter_R5','R6':'TowerCenter_R6','R7':'TowerCenter_R7'}
LIST={'R1':['guard_summary'],'R2':['orders','final_summary'],'R3':['by_site'],'R3GS':['summary'],
      'R4':['summary'],'R5':['summary_test','two_summary','paired_summary'],'R6':['summary','paired_summary'],
      'R7':['summary','gains','all_buttons_summary','button_budget','common_tilt_summary']}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def table(p,ls):
    with p.open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in ls for k in r)));w.writeheader();w.writerows(ls)
def load(name):
    with (E/(name+'.csv')).open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def ingest():
    E.mkdir(exist_ok=True);files=[]
    for version,path in NAMES.items():
        src=ROOT.parent/path
        for name in LIST[version]:
            old=src/'results'/(name+'.csv');p=E/(version+'_'+name+'.csv')
            if p.exists():assert sha(old)==sha(p)
            else:shutil.copyfile(old,p)
            files.append(dict(part=version,original=old.relative_to(ROOT.parent).as_posix(),copy=p.name,
                        bytes=p.stat().st_size,sha256=sha(p)))
        doc=src/('结论与边界.md' if version=='R1' else '研究结论.md')
        files.append(dict(part=version,original=doc.relative_to(ROOT.parent).as_posix(),copy='',
                          bytes=doc.stat().st_size,sha256=sha(doc)))
    table(E/'origins.csv',files)
    print('historical source tables retained',sum(bool(r['copy'])for r in files))
def row(name,**fields):
    a=[r for r in load(name)if all(r[k]==str(v)for k,v in fields.items())]
    if len(a)!=1:raise ValueError((name,fields,len(a)))
    return a[0]
def confirm():
    for r in load('origins'):
        if r['copy']:assert sha(E/r['copy'])==r['sha256']
    g=row('R1_guard_summary',id='G_min');h=row('R1_guard_summary',id='G_plus')
    assert [int(t['stops'])for t in (g,h)]==[117,127] and g['rings']=='27-36-28-26'
    assert [round(float(q[k]),2) for q in (g,h) for k in ('sqrt_pct','linear_pct')]==[88.35,89.94,92.69,93.62]
    tests=[r for r in load('R2_final_summary')if r['dataset']=='all']
    assert len(tests)==16 and [t['name'] for t in tests if t['passed']=='70']==['A','order']
    assert [round(100-float(row('R2_orders',order=o)[k]),2)for o in ['3-2-1-4','2-3-4-1']for k in ['root_pct','linear_pct']]==[.23,.67,.14,.46]
    assert sum(int(r['hit'])for r in load('R3_by_site'))==1037
    assert [row('R3GS_summary',variant=k)['hit']for k in ['bim','v1','tp']]==['528','100','86']
    assert row('R3GS_summary',variant='v1')['under_threshold_correct']=='410'
    for k,before,after in [('BlockR',200,206),('5406',186,195),('v1',38,197),('TP1',36,209)]:
        r=row('R4_summary',split='repeat',view=k)
        assert (int(r['s3_hit']),int(r['sg_hit']))==(before,after)
    for k,n in [('visual',784),('dual',786)]:
        r=row('R5_summary_test',arm='all',kind=k)
        assert int(r['hit50'])==n and r['selected']=='807'
    assert row('R5_two_summary',arm='all',kind='all2')['hit50']=='804'
    assert row('R6_paired_summary',part='test',mode='main',cm=15,dz=2,view='all')['r5_hits']=='787'
    assert row('R6_paired_summary',part='test',mode='main',cm=15,dz=2,view='all')['r6_hits']=='803'
    assert [row('R7_summary',scenario='main',view='all',policy=k)['hit']for k in ('r6','single','paired')]==['798','837','855']
    assert [row('R7_all_buttons_summary',subset='all',policy=k)['menus_bad']for k in ('r6','paired')]==['634','98']
    print('historical comparisons verified, denominators remain separate')
if __name__=='__main__':ingest();confirm()
