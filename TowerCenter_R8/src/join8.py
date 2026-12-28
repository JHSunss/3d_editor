"""One row per measured option, for local comparisons on historic pairs."""
from stats8 import C,grouped
import csv,json,sys
def join(part,tag=2):
    out=[]
    for (a,i),s in grouped(part,tag).items():
        p=C/'lines'/part/str(tag)/a/(i+'.json')
        info=json.loads(p.read_bytes()) if p.is_file()else {}
        for r in s:
            if r.get('rho') and r.get('rho')>=1.30:
                assert str(r['rank']) in info,(a,i,r['rank'])
                r.update(info[str(r['rank'])])
            out.append(r)
    f=C/('probes_plus_'+part+str(tag)+'.csv')
    with f.open('w',encoding='utf-8-sig',newline='')as fp:
        w=csv.DictWriter(fp,fieldnames=list(dict.fromkeys(k for r in out for k in r)))
        w.writeheader();w.writerows(out)
    print(part,tag,len(out),flush=True)
if __name__=='__main__':
    for s in sys.argv[1:]:
        part=s.split(':')[0];tag=int(s.split(':')[1])if ':'in s else 2
        join(part,tag)
