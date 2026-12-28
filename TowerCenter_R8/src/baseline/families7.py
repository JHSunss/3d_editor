"""Alternative contours derived from a regular-polygon family in the image only."""
import numpy as np
import math
from menu5 import make_menu
from score4 import centers,size,initial,legacy,cap
from shape7 import (original,create,shape,pack,first_of,variants,center,margin,polygon,
                    normals,similar,eligible_image)

def rating(a,width,height):
    ar=a[None]
    p=ar.transpose(2,0,1)
    raw,j,quality=legacy(ar,width,height)
    base=initial(ar,raw,width,height)
    peer=.40*cap(p[63]/1.25)+.27*cap(p[64]/.59)+.22*cap(p[62]/3.8)+.11*cap(p[70]/.58)
    tri=base-.025*(1.-cap(p[26]/1.65))-.075*cap((p[50]+2*p[51]-4)/12.)-.092*(1.-peer)
    ang=cap((p[19]+p[20]-.30)/.60)
    braces=.40*cap(p[28]/9)+.36*ang+.24*cap(p[26]/3)
    confirm=.45*braces+.20*cap(p[30]/4)+.20*cap(p[37]/.6)+.15*peer
    sq=raw*.75+.25*confirm-.15*cap((p[49]-27)/15)*(1.-.8*ang)
    return np.where(p[6]==3,tri,sq)[0]

def blend(b,c,tag,w=.70,sw=.50):
    return create(b,tag,center(b)*w+center(c)*(1.-w),b['side']*sw+c['side']*(1.-sw))
def inward(im,b):
    if b is None:return {}
    x=variants(im,b)
    y=blend(x['infit'],x['moment'],'balanced')
    z=blend(x['infit'],x['moment'],'supported',1.,.38)
    x.update(balanced=y,supported=z)
    return x
def average(pts,weight):
    return (weight[:,None]*pts).sum(0)/max(1.e-10,float(weight.sum()))

def family(table,score,b,ref,w,h):
    if b is None:return {}
    # Express all proposals relative to an observed edge, allowing for close concentric structures.
    n=b['n'];s=b['side'];p=center(b);xy=centers(table)
    length=size(table)
    angle=np.arctan2(table[:,4],table[:,3]);z=n*(angle-b['theta'])
    turn=np.arctan2(np.sin(z),np.cos(z))/n
    dist=np.linalg.norm(xy-p,axis=1)/s
    take=(table[:,0]>0)&(table[:,6]==n)&(abs(turn)<.19)&(dist<.49)&(length>.52*s)&(length<1.65*s)
    ids=np.flatnonzero(take)
    if not len(ids):return {}
    row=table[ids]
    score0=score[ids];points=xy[ids];sides=length[ids];rot=turn[ids]
    anchor=ids[int(score0.argmax())]
    old=table[anchor]
    pool={'unadjusted':create(b,'unadjusted',old[1:3],old[5],angle[anchor])}
    from_edge=margin(b,w,h)
    direction=p-np.array([w,h])/2;direction/=max(1.,np.linalg.norm(direction))
    if from_edge<.085:
        target=p+s*direction*.135;scale=s*1.10
    else:
        target=center(ref);scale=ref['side']
    local=((np.linalg.norm(points-target,axis=1)/(.195*s))**2+(np.log(sides/scale)/.25)**2+(rot/.115)**2)
    weights=np.exp(3.*(score0-score0.max())-.48*local)
    top=int(np.argmax(weights))
    pool['restored']=create(b,'restored',points[top],sides[top],angle[ids[top]])
    # Keep a proposal with support closest to the missing side when only a fragment is visible.
    stronger=weights*(.5+np.clip(row[:,12],0,1))*(.6+np.clip(row[:,13],0,1))
    merged=np.c_[points,sides,s*rot]
    vec=average(merged,stronger)
    for _ in range(3):
        err=np.linalg.norm(merged-vec,axis=1)/s
        vec=average(merged,stronger/(.07+err))
    pool['consensus']=create(b,'consensus',vec[:2],vec[2],b['theta']+vec[3]/s)
    pool['hybrid']=blend(pool['consensus'],ref,'hybrid',.5,.35)
    # Alternate center from intersecting aligned proposals. No physical ruler.
    near=np.linalg.norm(points-p,axis=1)/s
    mix=np.exp(4.*(score0-score0.max())-.5*((rot/.135)**2+(near/.23)**2+(np.log(sides/s)/.30)**2))
    geom=average(merged,mix)
    pool['mean']=create(b,'mean',geom[:2],geom[2],b['theta']+geom[3]/s)
    pool['inside_mean']=blend(pool['mean'],ref,'inside_mean',.5,.1)
    pool['perimeter']=create(b,'perimeter',.63*target+.37*geom[:2],.65*scale+.35*geom[2],b['theta']+.4*geom[3]/s)
    close=np.exp(-.35*local)
    alt=(np.linalg.norm(points-p,axis=1)/s>.05)|(np.abs(np.log(sides/s))>.09)
    if alt.any():
        j=int(np.argmax(np.where(alt,score0+.28*close,-10.)))
        pool['next']=create(b,'next',points[j],sides[j],angle[ids[j]])
    return pool

def options(im,table,menu=None):
    # The old ordering is reproduced even when run outside the rendering project.
    h,w=im.shape[:2]
    m=make_menu(table) if menu is None else menu
    head=original(m);ret={'r6':head}
    if not head:return dict(r6=[])
    values=rating(table,w,h)
    for code,n in [('tri',3),('quad',4)]:
        anchor=first_of(head,n)
        if not anchor:continue
        x=inward(im,anchor)
        fam=family(table,values,anchor,x['balanced'],w,h)
        for k,b in {**x,**fam}.items():ret[code+'_'+k]=b
    return ret
def low_menus(c):
    prior=c['r6']
    if not prior:return {k:[] for k in ('r6','control','inside','fit','family','rank')}
    primary='tri' if prior[0]['n']==3 else 'quad'
    t=lambda k:c.get('tri_'+k)
    a=lambda k:c.get(primary+'_'+k)
    def keep(head,*more):return pack(prior[:head]+list(more)+prior[head:])
    return dict(r6=prior,control=keep(4,t('plain80')),inside=keep(4,t('moment')),
       fit=keep(4,t('infit')),balanced=keep(4,t('balanced')),
       rank=keep(3,a('restored'),a('next')),family=keep(3,t('balanced'),a('consensus')),
       cluster=keep(3,t('balanced'),a('perimeter')),joint=keep(3,t('infit'),a('inside_mean')),
       support=keep(3,t('supported'),a('hybrid')),centered=keep(3,t('inside_mean'),a('perimeter')))

def high_menus(c,u,dz=2):
    base=c['r6'];higher=u['r6']
    def hv(x):
        if not x:return None
        q=dict(x,method='upper_'+x['method'],source=dz)
        return q
    alts=[hv(b) for b in higher]
    h0=alts[0] if alts else None;h1=alts[1] if len(alts)>1 else None
    inner=c.get('tri_balanced');alt=u.get('tri_balanced')
    def make(head,*other):return pack(base[:head]+list(other)+base[head:]+alts)
    return {'height':make(4,h0),'twin':make(3,h0,inner),'high_inner':make(3,h0,hv(alt)),
            'pair_fit':make(3,h0,c.get('tri_infit')),'both':make(2,h0,inner,hv(alt)),
            'alternate':make(2,h0,h1,inner),'consensus':make(3,h0,c.get('tri_inside_mean')),
            'upper_first':pack(alts[:2]+base[:2]+[hv(alt)]+alts[2:])}
