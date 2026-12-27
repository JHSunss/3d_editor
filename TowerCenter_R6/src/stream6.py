"""Optional staged processing of a slow renderer.
Only completed first-frame menus participate. All jobs are resumed after final preparation.
The cached prefix must match the final menu before scoring.
"""
from base6 import *
from jobs6 import verify_lock
def index(batch,part,a):
    from choose5 import human
    verify_lock(batch,part)
    target=A/f'{part}_clicks_{a}.json'
    assert not target.exists(),'A staged or complete index already exists'
    partial={};ready=[]
    for r in plan(part):
        uid=r['id'];file=C/'menu'/part/a/(uid+'.json')
        if not file.exists():continue
        if not all(viewpath(part,a,uid,cm,dz).exists() for cm in r['levels'] for dz in [2,5]):continue
        ready.append(uid)
        box,_=human(a,r,read(file))
        if box:partial[uid]={k:v for k,v in box.items() if k!='rating'}
    assert partial and len(ready)<216
    save(C/f'{part}_{a}_prefix.json',dict(ids=ready,boxes=partial))
    save(target,partial)
    print('partial preparation',a,len(ready),flush=True)
def verify(part,a):
    src=C/f'{part}_{a}_prefix.json'
    menu=read(A/f'{part}_menu_{a}.json')
    assert len(menu)==216
    if src.exists():
        initial=read(src);allboxes=clicks(part,a)
        for uid in initial['ids']:
            assert initial['boxes'].get(uid)==allboxes.get(uid)
        print('All completed prefix clicks and missing candidates match final data',len(initial['ids']))
if __name__=='__main__':
    if sys.argv[1]=='index':index(*sys.argv[2:5])
    elif sys.argv[1]=='verify':verify(*sys.argv[2:4])
