"""Record input provenance. This never changes the frozen inputs from earlier releases."""
from pathlib import Path
import hashlib,sys,csv,json
R=Path(__file__).resolve().parents[1]
def sha(p):
    with p.open('rb')as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def list_files(part):
    mats=sorted(p for p in (R/'cache'/part).rglob('*.jpg'))
    count={'views':6048,'native':3600,'localstress':576,'extended':1440}
    if len(mats)!=count[part]:raise ValueError((part,len(mats),count[part]))
    path=R/'logs'/('hashes_'+part+'.txt');path.parent.mkdir(exist_ok=True)
    with path.open('w',encoding='utf-8',newline='\n')as f:
        for j,p in enumerate(mats,1):
            f.write(sha(p)+'  '+p.relative_to(R).as_posix()+'\n')
            if not j%1500:print(part,j,flush=True)
    print('hashed',part,len(mats),flush=True)
def origins():
    S=R.parent;entries=[]
    for part in ['TowerCenter_R3','TowerCenter_R3_GS','TowerCenter_R4','TowerCenter_R5','TowerCenter_R6','TowerCenter_R7','TowerOrbit_R5']:
        src=S/part
        keys=[p for p in (src/'src').glob('*')if p.is_file() and p.suffix in ('.py','.js','.cjs')]
        keys+=list(src.glob('SHA256SUMS.txt'))
        for p in keys:entries.append((p.relative_to(S).as_posix(),sha(p)))
    for p in [S/'BlockR_TowerPriors_TP1/cache/LeGS_v1.ply',S/'BlockR_TowerPriors_TP1/models/BlockR_LeGS_TP1.ply',
              S/'TowerCenter_R3_GS/design/inputs.json',S/'TowerCenter_R3/design/BlockR.json',S/'TowerCenter_R3/design/5406.json']:
        entries.append((p.relative_to(S).as_posix(),sha(p)))
    (R/'design/input_sources.json').write_text(json.dumps(dict(entries),sort_keys=True,indent=1),encoding='utf8')
    print('source hashes',len(entries),flush=True)
def merge():
    rows=sum(((R/'logs'/('hashes_'+part+'.txt')).read_text(encoding='utf8').splitlines()for part in ['views','native','localstress','extended']),[])
    assert len(rows)==11664 and len({v.split('  ',1)[1]for v in rows})==11664
    target=R/'design/image_hashes.txt'
    target.write_text('\n'.join(rows)+'\n',encoding='utf8',newline='\n')
    print('All generated inputs',len(rows),'distinct files',len(set(q[:64] for q in rows)),'distinct byte streams')
if __name__=='__main__':
    for part in sys.argv[1:]or ['views','native','localstress','extended','origins','merge']:
        if part=='merge':merge()
        elif part=='origins':origins()
        else:list_files(part)
