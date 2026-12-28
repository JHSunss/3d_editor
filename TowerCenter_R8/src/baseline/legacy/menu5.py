"""Unchanged R5 menu policy with local imports. No image labels."""
import numpy as np,math
from score4 import initial,centers,size,rank,cap,legacy
from policy4 import apply
cuts=dict(tt=.64,tq=.60)
W,H=1920,1080
def make_menu(a):
    # Reproduce R4 scores up through the pre-gate ranking. Retain one of each shape.
    e=a[None];p=e.transpose(2,0,1)
    raw,old,quality=legacy(e,W,H);base=initial(e,raw,W,H)
    peer=.40*cap(p[63]/1.25)+.27*cap(p[64]/.59)+.22*cap(p[62]/3.8)+.11*cap(p[70]/.58)
    tri=base-.025*(1.-cap(p[26]/1.65))-.075*cap((p[50]+2*p[51]-4)/12.)-.092*(1.-peer)
    ang=cap((p[19]+p[20]-.30)/.60)
    braces=.40*cap(p[28]/9)+.36*ang+.24*cap(p[26]/3)
    confirm=.45*braces+.20*cap(p[30]/4)+.20*cap(p[37]/.6)+.15*peer
    sq=raw*.75+.25*confirm-.15*cap((p[49]-27)/15)*(1.-.8*ang)
    score=np.where(p[6]==3,tri,sq)[0]
    z=rank(e,w=W,h=H)
    primary=int(apply(z,**cuts)['idx'][0])
    priority=[primary,int(z['outer'][0]),int(z['jq'][0]),int(z['jn'][0]),int(old[0])]
    order=priority+list(np.argsort(-score,kind='stable'))
    xy=centers(a);side=size(a);theta=np.arctan2(a[:,4],a[:,3]);ns=a[:,6].astype(int)
    keep=[];menu=[]
    for i in order:
        if i in keep or a[i,0]<=0 or side[i]<20 or ns[i] not in (3,4) or not (0<=xy[i,0]<W and 0<=xy[i,1]<H):continue
        if any(ns[i]==ns[j] and np.linalg.norm(xy[i]-xy[j])<.12*min(side[i],side[j]) and
               abs(math.log(side[i]/side[j]))<.18 and math.cos(ns[i]*(theta[i]-theta[j]))>.90 for j in keep):continue
        keep.append(i)
        menu.append(dict(index=int(i),u=float(xy[i,0]),v=float(xy[i,1]),theta=float(theta[i]),side=float(side[i]),n=int(ns[i]),rank=len(keep),rating=float(score[i])))
        if len(keep)==5:break
    return menu
