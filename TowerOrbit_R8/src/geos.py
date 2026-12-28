"""R6 geometry adapters and physical surface coordinates. No flight rule is imported."""
from core import *
from dataclasses import dataclass
import base64,re
from scipy.sparse.csgraph import connected_components
from scipy.sparse import csr_matrix
from collections import Counter, defaultdict

MESH=CACHE/"mesh"
DATA=ROOT/"data"
REPORT=ROOT/"reports"
RULES=ROOT/"rules"
REF=ROOT/"reference"
R5=SRC/"TowerOrbit_R5"
def unit(a):
    return np.asarray(a,float)/max(np.linalg.norm(a),1.e-16)
def pos_dir(a):
    b=unit(a);return -b if b[abs(b).argmax()]<0 else b

def read_mesh(group,name):
    root=MESH/group
    p=read(root/(name+".json"))
    with (root/(name+".bin")).open("rb") as f:
        V=np.fromfile(f,"<f8",3*p["vertices"]).reshape(-1,3)
        F=np.fromfile(f,"<i4",3*p["triangles"]).reshape(-1,3)
        fo=np.fromfile(f,"<i4",p["units"]+1)
        own=np.fromfile(f,"<i4",p["triangles"])
        assert not f.read(1)
    assert p["audit"]["pass"] and len(F)==fo[-1] and V[:,2].max()-p["top"]<1.e-6
    p.update(fo=fo,V=V,F=F,own=own,z=np.array(p["zones"],"i4"),ref=False)
    return p

def source_mesh(name):
    """R4 adapters read only the original triangle data, not previous scores."""
    assert name in ("BlockR","5406")
    sys_path=__import__("sys").path
    path=str(SRC/"TowerOrbit_R4"/"src")
    if path not in sys_path:sys_path.append(path)
    from scene import blockr,four_leg
    V,F,fo,z,ids=blockr() if name=="BlockR" else four_leg()
    F=np.ascontiguousarray(F,"i4");fo=fo.astype("i4");z=z.astype("i4")
    ids=list(map(str,ids))
    own=np.repeat(np.arange(len(ids),dtype="i4"),np.diff(fo))
    if name=="BlockR":
        rows0={r["ID"]:r for r in rows(SRC/"BlockR_Final/BlockR/Data/inventory.csv")}
        def kind(i,k):
            s=rows0[k]["集合"]
            if z[i]==2:return dict(joint="joint",legs="chord",web="brace",access="ladder").get(s,"misc")
            if z[i]==3:return "radio" if k.startswith("RR-") else "panel" if k.startswith(("ANT-","FLAT-")) else "dish"
            return s
    else:
        rows0={r["编号"]:r for r in rows(SRC/"BIM_5406_v2/data/elements.csv")}
        def kind(i,k):
            row=rows0[k];g=int(row["构件组"].split()[0])
            if z[i]==2:
                if g==4:return "joint" if row["类型"] in ["Joint cleats and bolt heads","Splice plates"] else "secondary"
                return {2:"chord",3:"brace",5:"ladder"}.get(g,"misc")
            if z[i]==3:return "radio" if k.startswith("RR-") else "panel" if k.startswith(("ANT-","AUX-")) else "dish" if k.startswith("MW-") else "shell_extra"
            return row["类型"]
    meta=dict(id=name,ref=True,top=float(V[:,2].max()),steel=30.18 if name=="BlockR" else 36.11,center=26. if name=="BlockR" else 34.,
           pieces=[],fo=fo,V=V,F=F,own=own,z=z,zones=z.tolist(),ids=ids,kinds=[kind(i,k) for i,k in enumerate(ids)],
           units=len(ids),triangles=len(F),vertices=len(V))
    return meta

def subparts(m,idx):
    """Separate mesh primitives by shared world coordinates. Copy only this object."""
    start,stop=m["fo"][idx:idx+2]
    v,iv=np.unique(m["V"][m["F"][start:stop]].reshape(-1,3),axis=0,return_inverse=True)
    faces=iv.reshape(-1,3)
    e=faces.ravel()
    adj=csr_matrix((np.ones(len(e),'i1'),(e,np.roll(faces,1,axis=1).ravel())),shape=(len(v),len(v)))
    n,l=connected_components(adj,directed=False)
    assert np.all(l[faces[:,0]]==l[faces[:,1]])
    out=[]
    for a in range(n):
        w=v[l==a]; ix=np.flatnonzero(l[faces[:,0]]==a)+start
        if len(w)<4 or len(ix)<4:continue
        # PCA for a small repeated extrusion, followed by exact bounds along its principal directions.
        _,_,axes=np.linalg.svd(w-w.mean(0),full_matrices=False)
        R=w@axes.T
        size=R.max(0)-R.min(0)
        if size.min()<1.e-7:continue
        center=.5*(R.max(0)+R.min(0))@axes
        out.append(dict(i=idx,c=center,d=size,ax=axes,faces=ix.astype("i4"),vol=np.prod(size)))
    out.sort(key=lambda q:-q["vol"])
    return out

def archive_parts(m):
    """Use source identifiers only to scope the search. Dimensions and spacing are measured on the mesh."""
    assert m["ref"]
    rec=[]
    for i,tag in enumerate(m["ids"]):
        if m["kinds"][i] not in ("radio","panel") and not (m["id"]=="5406" and tag.startswith(("CLP-","FIX-RR-"))):continue
        parts=subparts(m,i)
        if not parts:continue
        if m["kinds"][i] in ("radio","panel"):
            main=parts[0]
            m["pieces"].append(dict(i=i,center=main["c"],axis=main["ax"],size=main["d"],shape="short" if tag.startswith(("AUX-","FLAT-")) else m["kinds"][i]))
        if tag.startswith(("ANT-",)):continue
        bank_pieces=[]
        for p in parts:
            dims=sorted(p["d"])
            if dims[0]>.0082 or dims[0]<.001 or dims[-1]<.035 or dims[1]<.0022:continue
            bank_pieces.append(p)
        if bank_pieces:rec.append((i,parts[0]["c"],bank_pieces))
    return rec
def synthetic_parts(m):
    rec=[]
    for p in m["pieces"]:
        i=p["i"]
        if not p["fin"]:continue
        q=[]
        for j,r in enumerate(p["fin"]):
            start=m["fo"][i]+12*(j+1)
            q.append(dict(i=i,c=np.array(r[:3]),d=np.array(r[3:]),ax=np.array(p["axis"]),faces=np.arange(start,start+12,dtype="i4")))
        rec.append((i,np.array(p["center"]),q))
    return rec
