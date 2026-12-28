from pathlib import Path
import sys
P=Path(__file__).resolve().parents[1];sys.path.insert(0,str(P/"src"))
from study7 import *
def check(name):
    group="blind8"
    task=tasks(group)[49];m=scene(group,task["name"]);a=load(group,task,m)
    s=read(CACHE/name)
    ix=(a["z"]==2)&a["macro"];assert ix.sum()==2048
    sampled=slice(4096,6144)
    p=a["P"][ix];e=np.array(s["P"]).reshape(-1,3)[sampled]
    im=np.where(a["face"][ix]!=np.array(s["face"])[sampled])[0]
    print("membership",im.shape,im[:12],"xyz gap",np.max(abs(p-e)))
    print("changed points",len(np.where((abs(p-e)>1.e-8).any(axis=1))[0]))
    use=(a["first"][ix]>0)&(a["first"][ix]<=2048)
    job=poses_for(group,m,entries(group)[m["id"]],task)[2]
    menu=[q for q in read(RULES/"freeze8.json")["menu"] if q["id"]=="R7U"]
    d=tuple(np.ascontiguousarray(a[k][ix]) for k in ("P","N","face","z","u"))
    H,t,seq,st,_,C=prepare7(geometry(m),dict(draw=d),job,menu)
    pred=st[0]*use
    same=np.where(pred!=np.array(s["state"])[sampled])[0]
    print("mask difference",np.where(use!=np.array(s["mask"])[sampled])[0][:12],"state",same[:12])
    for i in same[:5]:
        print(i,pred[i],s["state"][4096+i],p[i],e[i],d[2][i],s["face"][4096+i])
if __name__=="__main__":check(sys.argv[1])
