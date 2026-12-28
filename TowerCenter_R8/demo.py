"""Independent replay from the exported photographs without tower or scene files."""
from pathlib import Path
import math,argparse,json
from pair import ROOT,evaluate,load_image,confirm
def replay(p):
    q=json.loads((p/'request.json').read_bytes())
    lo=load_image(p/'first.jpg');up=load_image(p/'upper.jpg')
    views,options,info=evaluate(lo,up,[q['cx'],q['cy']],q['focal'],q['rise'],q['mode'])
    choice=confirm(options,q['select'])
    # Reference and truth are opened only after displaying and confirming.
    r=json.loads((p/'reference.json').read_bytes())
    def require(flag,msg):
        if not flag:raise ValueError((p.name,msg))
    require([x['box']['rank']for x in options]==r['menus']['r8b'],'display order')
    for x in options:
        a=r['cards'][x['box']['rank']-1]
        for k in ['n','u','v','side','source','theta']:
            require(abs(x['box'][k]-a['box'][k])<=.0001,k)
        require(x['result']['accepted']and a['accepted'],'confirmation')
        for k in ['ex','ey','hat_h','move_x','move_y']:
            require(abs(x['result'][k]-a['measurement'][k])<.0002,k)
    require(info['tested']==len(r['cards']),'internal candidate count')
    require(bool(choice)==any(r['cards'][k-1]['eligible']for k in r['menus']['r8b']),'selection')
    val='manual skip'
    if choice is not None:
        err=math.dist(choice['first'],r['truth'])
        val='XY %+.3f, %+.3f m | error %.2f cm'%(*choice['first'],err*100)
    print(p.name,'OK',len(options),'options',val,flush=True)
if __name__=='__main__':
    folders=sorted(p for p in (ROOT/'samples').iterdir() if p.is_dir() and (p/'request.json').is_file())
    cmd=argparse.ArgumentParser(description=__doc__)
    cmd.add_argument('sample',nargs='?',type=int,default=1,choices=range(1,len(folders)+1))
    cmd.add_argument('--all',action='store_true');args=cmd.parse_args()
    if args.all and len(folders)!=13:raise ValueError('Incomplete replay set')
    for p in folders if args.all else [folders[args.sample-1]]:replay(p)
