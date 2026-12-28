"""Extract the independent package. Use external dependencies only for CV inference."""
import zipfile,subprocess,tempfile,json,os,sys,re
from pathlib import Path
from urllib.parse import unquote
root=Path(__file__).resolve().parents[1]
def links(folder):
    folder=folder.resolve()
    for name in ['README.md','研究结论.md','index.html','飞手盲测.html','output/pdf/从四圈航线到一次选框_R1-R8.html']:
        p=folder/name;txt=p.read_text(encoding='utf8')
        assert '@@' not in txt and '__TOTAL__' not in txt
        args=re.findall(r'\]\(([^)]+)\)',txt)if p.suffix=='.md'else re.findall(r'<a [^>]*?href="([^"]+)"',txt)
        for x in args:
            plain=unquote(x.split('#')[0])
            if not plain:
                if '#'in x:assert 'id="'+x.split('#',1)[1]+'"' in txt,(name,x)
                continue
            rel=(p.parent/plain).resolve()
            assert rel.is_relative_to(folder) and rel.exists(),(name,x)
        print('links',name,len(args),flush=True)
def run():
    (root/'cache').mkdir(exist_ok=True)
    scratch=Path(tempfile.mkdtemp(prefix='verify8_',dir=root/'cache'))
    dest=(scratch/'TowerCenter_R8').resolve()
    with zipfile.ZipFile(root/'TowerCenter_R8.zip')as z:
        paths=z.namelist();assert len(paths)==len(set(paths))
        for n in paths:assert (scratch/n).resolve().is_relative_to(dest)
        z.extractall(scratch)
    links(dest)
    (root/'logs').mkdir(exist_ok=True);(root/'logs/standalone_path.txt').write_text(str(dest),encoding='utf8')
    cmd=[sys.executable,'-B','-X','utf8']
    subprocess.run(cmd+['verify.py'],cwd=dest,check=True)
    subprocess.run(cmd+['tests/metrics_audit.py'],cwd=dest,check=True)
    subprocess.run(cmd+['tests/geometry.py'],cwd=dest,check=True)
    env=os.environ.copy()
    cvroot=root.parent/'TowerCenter_R3/.runtime'
    if cvroot.is_dir():env['PYTHONPATH']=str(cvroot)
    for opts in [['demo.py','--all'],['tests/local.py'],['pair.py','--first','examples/lower.jpg','--upper','examples/return.jpg',
      '--rise','2','--mode','opposite','--cx','962.0527272727272','--cy','536.329090909091','--focal','1350.2872727272727','--out','my_test.html']]:
        subprocess.run(cmd+opts,cwd=dest,env=env,check=True)
    page=(dest/'my_test.html').read_text(encoding='utf8')
    assert '"local":true'in page and 'data:image/jpeg;base64,' in page and '@@'not in page
    print('Portable package OK',dest,flush=True)
if __name__=='__main__':run()
