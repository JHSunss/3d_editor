"""Test release contents after extracting in a fresh workspace."""
import os,sys,subprocess,tempfile,zipfile,re
from pathlib import Path
from urllib.parse import unquote
R=Path(__file__).resolve().parents[1]
def check_links(folder):
    for key in ('README.md','研究结论.md','index.html'):
        path=folder/key
        txt=path.read_text(encoding='utf8')
        assert '@@' not in txt
        refs=re.findall(r'\]\(([^)]+)\)',txt) if path.suffix=='.md' else re.findall(r'href="([^"]+)"',txt)
        for ref in refs:
            rel=unquote(ref.split('#')[0])
            if not rel:continue
            p=(folder/rel).resolve()
            if not p.is_relative_to(folder) or not p.is_file():raise ValueError((key,ref))
        print('links OK',key,len(refs))
def main():
    (R/'cache').mkdir(exist_ok=True)
    p=Path(tempfile.mkdtemp(dir=R/'cache',prefix='portable_'))
    target=(p/R.name).resolve()
    with zipfile.ZipFile(R/'TowerCenter_R6.zip') as z:
        for name in z.namelist():assert (p/name).resolve().is_relative_to(target)
        z.extractall(p)
    check_links(target)
    (R/'logs').mkdir(exist_ok=True)
    (R/'logs'/'package.txt').write_text(str(target),encoding='utf8')
    cmd=[sys.executable,'-B','-X','utf8']
    subprocess.run(cmd+['verify.py'],cwd=target,check=True)
    env=os.environ.copy()
    local=R.parent/'TowerCenter_R3'/'.runtime'
    if local.is_dir():env['PYTHONPATH']=str(local)
    subprocess.run(cmd+['demo.py','--all'],cwd=target,env=env,check=True)
    print('Independent package ok',target)
if __name__=='__main__':main()
