"""Distribute only portable evidence, public documentation and selected replay inputs."""
from pathlib import Path
import zipfile,hashlib
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def pack():
    paths=['README.md','研究结论.md','.gitignore','index.html','飞手盲测.html','pair.py','compare.py','demo.py','run.py','verify.py','requirements.txt']
    allow={'.py','.txt','.csv','.jpeg','.jpg','.html','.tpl','.js','.cjs','.css','.pdf','.md','.json','.gz','.png'}
    for d in ['design','results','samples','evidence','examples','report','src','tests','output/pdf']:
        for p in sorted((ROOT/d).rglob('*')):
            if not p.is_file() or p.suffix.lower() not in allow or '__pycache__' in p.parts:continue
            paths.append(p.relative_to(ROOT).as_posix())
    assert len(paths)==len(set(paths))
    assert len([s for s in paths if s.endswith('.pdf')])==1
    checks={x:sha(ROOT/x)for x in sorted(paths)}
    (ROOT/'SHA256SUMS.txt').write_text(''.join(h+'  '+k+'\n'for k,h in checks.items()),encoding='utf8',newline='\n')
    dest=ROOT/'TowerCenter_R8.zip';temp=dest.with_suffix('.wip')
    with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED,compresslevel=6)as z:
        for s in sorted(paths+['SHA256SUMS.txt']):z.write(ROOT/s,'TowerCenter_R8/'+s)
    with zipfile.ZipFile(temp) as z:
        assert z.testzip()is None
        for s,h in checks.items():
            assert hashlib.sha256(z.read('TowerCenter_R8/'+s)).hexdigest()==h
    temp.replace(dest)
    print(dest,len(paths)+1,dest.stat().st_size,sha(dest),flush=True)
if __name__=='__main__':pack()
