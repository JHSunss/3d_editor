"""Reproduce the original rotating triangle order in every JS engine.
Save a sparse permutation relative to a robust integer ordering. No camera information or scores enter this file."""
from pathlib import Path
import sys,json,base64,hashlib,zlib
P=Path(__file__).resolve().parents[1];sys.path.insert(0,str(P/"src"))
from surfaces import *
def encode(stream):
    buffer=bytearray()
    def varint(y):
        y=int(y)
        while y>=128:buffer.append((y&127)|128);y>>=7
        buffer.append(y)
    old=-1
    for j,delta in stream:
        varint(j-old);old=j;varint(int(2*delta if delta>0 else -2*delta-1))
    return base64.b64encode(buffer).decode("ascii")
def compute(m,c,group):
    levels=m["z"][m["own"]];n=len(levels)
    ix=np.arange(n,dtype="i4")
    w,v=triangle_stats(m["V"],m["F"],ix)
    def order(a):return np.lexsort((a[:,4],a[:,3],a[:,5],a[:,1],a[:,0],a[:,2],levels))
    ref=order(v);scale=173205.08075688773
    for k in range(100):
        offset=(.5+k*.38196601125)%1.
        values=scale*v+offset
        security=np.min(abs(values-np.rint(values)))
        if security>2.e-7:break
    assert security>2.e-7
    baseline=order(np.floor(values))
    rev=np.empty_like(baseline);rev[baseline]=np.arange(n)
    correction=rev[ref]-np.arange(n);changed=np.flatnonzero(correction)
    assert np.array_equal(baseline[correction+np.arange(n)],ref)
    patch=encode(zip(changed,correction[changed]))
    crc=hashlib.sha256(ref.astype("<u4").tobytes()).hexdigest()
    return dict(c=c,n=n,o=offset,p=patch),dict(group=group,site=c["id"],faces=n,changed=len(changed),sha256=crc,bound=float(security))
def build():
    book={};check=[]
    for group in ["blind8","confirm8","frame8","twin8","tall8"]:
        for x in read(P/"data"/(group+".json")):
            c=x["config"];name=c["id"];code=name+"_"+c.get("frame8","plain")
            item,stats=compute(scene(group,name),c,group);book[code]=item;check.append(stats)
        print(group,len(book),sum(q["changed"] for q in check),flush=True)
    assert len(book)==290
    f=P/"data"/"stable_order8.json"
    f.write_text(json.dumps(book,ensure_ascii=False,allow_nan=False,separators=(",",":")),encoding="utf8")
    save(P/"reports"/"triangles8.json",check)
    print("Tie order",sum(q['faces'] for q in check),f.stat().st_size)
if __name__=="__main__":build()
