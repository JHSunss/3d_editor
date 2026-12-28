"""Paired, pre-specified mechanism studies. Hold the height law, count and exposure list fixed unless targeted."""
from study7 import *
from paths7 import copyrule,proposal
from allocation import RingRoute
import sys
def stripped(r,mode):
    assert set(mode)<=set(["flat","fixed_radius","phase0"])
    turns=[]
    for t0 in r.turns:
        t=list(t0)
        if "flat" in mode:t[2]=t[3]=.5*(t[2]+t[3])
        if "fixed_radius" in mode:t[0]=t[1]=.5*(t[0]+t[1])
        if "phase0" in mode:t[7]=0.
        turns.append(tuple(t))
    return RingRoute(r.family,r.counts,tuple(turns))
def make():
    frozen=read(RULES/"freeze7.json")
    u=next(x for x in frozen["choices"] if x["id"]=="R7U")
    assert len(u["rings7"])==3 and [x["n"] for x in u["rings7"]]==[18,28,28]
    ref={p["id"]:p for p in frozen["menu"]}
    controls=[copyrule(u,"Level",contrast=["flat","fixed_radius"]),
       copyrule(u,"RadiusOnly",contrast=["flat"]),copyrule(u,"DropOnly",contrast=["fixed_radius"]),
       copyrule(u,"Phase0",contrast=["phase0"])]
    def modified(name,ii,drop=False,**kw):
        q=copyrule(u,name)
        ring=q["rings7"][ii];ring.update(kw)
        if drop:
            for k in ["second","every","start","bx"]:ring.pop(k,None)
        controls.append(q)
    modified("Base24",2,n=24)
    modified("Base14",2,r=14,z=7.5,p=-28)
    modified("BaseOld",2,r=14,z=7.5,p=-28,n=24,phase=0.)
    modified("NoDouble",1,drop=True)
    modified("HalfDouble",1,every=2)
    modified("HalfB",1,every=2,start=1)
    modified("Top12",0,n=12)
    modified("Mid24",1,n=24)
    modified("Shallow",1,second=-39.)
    modified("Steep",1,second=-59.)
    # One optional known-height signal reversal for prior sensitivity only.
    menu=[ref[k] for k in ["A","MixU","U20","MixK","Swap10","R7U","R7K","F72U","F64U","F56U"]]+controls
    path=RULES/"contrasts7.json"
    assert not (OUT/"mechanisms_cases.csv").exists()
    save(path,dict(created=datetime.datetime.now(datetime.timezone.utc).isoformat(),freeze=digest(RULES/"freeze7.json"),source=digest(ROOT/"src/contrasts7.py"),
       menu=menu,objective="Four-way geometry intervention, fixed exact centres of the station cells on average, identical exposures with equal count except dedicated shot and station tests. R7U unchanged. Overall T law and original clipping retained even on low towers. No new selections from this sample.",
       evaluate="check7: 60 fresh sites, 3 conditions each. Tall7: 30 additional sites. R6 historical as a labelled retrospective."))
    print("Fixed post-selection controls",len(controls),len(menu),flush=True)
def run(group,names):
    frozen=read(RULES/"contrasts7.json");items={q["id"]:q for q in frozen["menu"]+read(RULES/"freeze7.json")["menu"]}
    assert frozen["freeze"]==digest(RULES/"freeze7.json")
    menu=[items[q] for q in names] if names else frozen["menu"]
    label={"check7":"mechanisms","tall7":"high","archive":"reference","retest":"back","library":"library"}[group]
    runtable(group,menu,label,units=True,bands=True)
if __name__=="__main__":
    for key in sys.argv[1:]:
        if key=="make":make()
        elif key=="check":run("check7",None)
        elif key=="tall":run("tall7",["MixU","A","MixK","Swap10","Plus10","N72","R7U","R7K","F72U","F64U","F56U","Level","DropOnly","BaseOld","NoDouble","HalfDouble"])
        elif key=="old":run("retest",["MixU","R7U","R7K","F56U","F64U","F72U","F56K","F64K","F72K"])
        elif key=="models":run("library",["MixU","R7U","R7K","Swap10","N72","Level","F72U","F64U","F56U"])
        elif key=="archive":run("archive",["A","MixU","MixK","Swap10","Plus10","N72","N64","N56","R7U","R7K","F56U","F64U","F72U","F56K","F64K","F72K","Level","DropOnly","BaseOld","HalfDouble"])
        else:raise ValueError(key)
