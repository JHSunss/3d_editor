"""Predetermined, balanced two-form pilot exercise. The selection never consults outcomes."""
from base8 import *
from fresh8 import aligned_pair
from review8 import source,spec
from ground8 import projection
from brief8 import ledger
sys.path.insert(0,str(ROOT))
from pair import image_url,ascard,webpage
def draw():
    rng=np.random.default_rng(8524630);picks=[]
    for part,n in [('main',36),('border',12)]:
        ids=poses8(part)
        codes=list(ARMS)*(n//4)
        rng.shuffle(codes)
        for j,a in enumerate(codes):
            q=ids[6*j+int(rng.integers(0,6))]
            picks.append((part,a,q['id'],j%2))
    g=read(A/'transfer.json')
    for cat in ('A3','A4','T3','T4','M1'):
        options=[n for n,q in g['models'].items()if q['kind']==cat]
        for j,a in enumerate(rng.choice(options,2,replace=False)):
            q=g['groups'][str(a)][int(rng.integers(6))]
            picks.append(('transfer',str(a),q['id'],j))
    for j,a in enumerate(rng.choice(list(ARMS),2,replace=False)):
        q=poses8('blank')[int(rng.integers(36))]
        picks.append(('blank',str(a),q['id'],j))
    rng.shuffle(picks)
    assert len(picks)==len(set(picks))==60 and sum(lst[-1] for lst in picks)==30
    file=A/'practice.json'
    z=dict(seed=8524630,plan=picks,description='60 preselected photographed positions without consulting outcomes. Two complementary forms give 30 R7 and 30 R8-B trials each. No feedback before submission. Not a real operator result.')
    if file.exists():assert json.loads(json.dumps(z))==read(file)
    else:save(file,z)
    return picks
def card_data(r,q,v,fold):
    a=r['arm'];case=r['case'];i=r['id']
    part,tag=spec(case);frames=aligned_pair(part,a,i,tag)
    options={}
    for version in ('r7','r8b'):
        opts=[]
        for rank in r['menus'][version]:
            b=r['cards'][rank-1]
            opts.append(dict(**ascard(b['box'],dict(b['measurement'],accepted=b['accepted'])),
                  eligible=b['eligible'],error=b['error_m'] if b['accepted']else None,correct=b['correct_type']))
        options[version]=opts
    ref=[]
    if v:
        for j,level in enumerate([0,r['dz']]):
            polygon,center=projection(q,v,level,q['shift']if j else [0.,0.])
            ref.append(dict(polygon=polygon,center=center))
    return dict(images=[image_url(x,1088,87)for x in frames],arm=a,id=i,section=case,fold=fold,
          menus=options,rise=r['dz'],truth=ref,kind='lattice'if v else 'pole'if case=='transfer'else 'empty')
def make():
    picks=draw();bank={}
    for case in ['main','border','blank','transfer']:
        keys={(a,i):f for p,a,i,f in picks if p==case}
        truth={(a,q['id']):(q,v)for a,q,v,fam in source(case)if(a,q['id'])in keys}
        for r in ledger(case):
            k=r['arm'],r['id']
            if k in keys:bank[case,*k]=card_data(r,*truth[k],keys[k])
    items=[bank[p,a,i]for p,a,i,j in picks]
    webpage(dict(local=False,cases=items),ROOT/'飞手盲测.html')
    print(len(items),Counter(s['kind']for s in items))
if __name__=='__main__':make()
