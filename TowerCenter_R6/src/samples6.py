"""Store compact original two-frame examples for independent pixel-level replay."""
from base6 import *
from jobs6 import pair_input
import shutil
def generate(part):
    index={(r['part'],r['arm'],r['id'],int(r['dz']),r['mode'],r['version'],r['scenario']):r
            for tab in ('scores','negative') for r in rows(D/(tab+'.csv'))}
    cases=[('old','b','zp138',2,'main','original'),('old','v','zp106',2,'main','original'),
           ('old','b','zp204',5,'main','original'),('old','v','zp065',2,'main','original')]
    for a in ARMS:
        pool=[r for r in index.values() if r['part']==part and r['mode']=='main' and r['arm']==a and r['version']=='r5' and r['dz']=='2' and r['accepted']=='True']
        q=max(pool,key=lambda r:float(r['error']));cases.append((part,a,q['id'],2,'main','original'))
    for a,mode,scenario,dz in [('v','light','bright',2),('b','light','dark',5),('f','negative','masked',2),('t','negative','invalid',2)]:
        r=next(x for x in index.values() if x['part']==part and x['mode']==mode and x['arm']==a and x['version']=='r6'
                    and x['scenario']==scenario and x['offered']=='True' and x['dz']==str(dz))
        cases.append((part,a,r['id'],dz,mode,scenario))
    listing=[]
    for j,(dataset,a,i,z,mode,s) in enumerate(cases,1):
        folder=ROOT/'samples'/('%02d_%s_%s_%dm'%(j,a,i,z))
        folder.mkdir(exist_ok=True,parents=True)
        im,other=pair_input(dataset,a,i,15,z,s)
        shutil.copyfile(viewpath(dataset,a,i),folder/'initial.jpg')
        name='upper.jpg' if s=='original' else 'upper.png'
        if s=='original':shutil.copyfile(viewpath(dataset,a,i,15,z),folder/name)
        else:put(folder/name,other)
        assert np.array_equal(other,pic(folder/name)) and np.array_equal(im,pic(folder/'initial.jpg'))
        box=clicks(dataset,a)[i]
        spec=dict(f=F,principal=PP.tolist(),relative_z=z,chosen={k:box[k] for k in ('u','v','n','theta','side')},second=name)
        save(folder/'input.json',spec)
        results=dict(part=dataset,scenario=s,arm=a,id=i,rank=box['rank'])
        for version in ('r5','r6'):
            q=index[dataset,a,i,z,mode,version,s]
            results[version]=dict(accepted=q['accepted']=='True',reason=q['reason'],status=q['status'],
                **{k:float(q[k]) if q.get(k) else None for k in ('ratio','ex','ey','error')})
        save(folder/'reference.json',results)
        listing.append(dict(folder=folder.name,part=dataset,arm=a,id=i,dz=z,scenario=s,
               r5=results['r5']['status'],r6=results['r6']['status']))
    table(ROOT/'samples'/'manifest.csv',listing)
    print('Sample replays',len(cases))
if __name__=='__main__':generate(sys.argv[1])
