"""Release only code, documentation, fixed results and compact two-frame replays."""
import zipfile,hashlib
from pathlib import Path
base=Path(__file__).resolve().parents[1]
def checksum(value):return hashlib.sha256(value).hexdigest()
def pack():
    names=['.gitignore','index.html','研究结论.md','README.md','requirements.txt','demo.py','verify.py','run.py']
    for d in ['design','results','src','tests','samples','report','reference']:
        for p in sorted((base/d).rglob('*')):
            if not p.is_file() or '__pycache__' in p.parts:continue
            if p.suffix not in ('.html','.md','.py','.cjs','.css','.js','.txt','.png','.jpg','.csv','.json'):continue
            if p.name.startswith('probe') and p.suffix=='.csv':continue
            names.append(p.relative_to(base).as_posix())
    assert len(set(names))==len(names)
    hashes={n:checksum((base/n).read_bytes()) for n in sorted(names)}
    listing=''.join(digest+'  '+k+'\n' for k,digest in hashes.items())
    (base/'SHA256SUMS.txt').write_text(listing,encoding='utf8')
    dest=base/'TowerCenter_R6.zip';temp=dest.with_suffix('.wip')
    with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in sorted(names+['SHA256SUMS.txt']):z.write(base/name,base.name+'/'+name)
    with zipfile.ZipFile(temp) as z:
        for n,h in hashes.items():assert checksum(z.read(base.name+'/'+n))==h,n
        assert z.testzip() is None
    temp.replace(dest)
    print(dest,len(names)+1,dest.stat().st_size,checksum(dest.read_bytes()))
if __name__=='__main__':pack()
