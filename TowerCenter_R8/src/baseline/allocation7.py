"""Refine the five-image-choice budget by observed shape and framing.
The reference dimensions and camera position are never used.
"""
from shape7 import *
from layout7 import alternate_menu,only,take
from design_a import elevate

def edge_strength(m,w=1920,h=1080):
    if not m:return 0.
    p=center(m[0])
    return float(np.max(np.abs(2.*p/np.array([w,h])-1.)))
def boundary(m,u):
    # Reserve more positions for the wider view if the leading contour touches a border,
    # or the object remains well off-axis even at the higher station.
    return bool((m and (margin(m[0])<.13 or edge_strength(m)>.72)) or
        (u and (margin(u[0])<.14 or edge_strength(u)>.60)))

def midpoint(ls):
    if not ls or ls[0]['n']!=3:return None
    b=ls[0]
    for x in ls[1:]:
        if x['n']!=3:continue
        small,large=sorted([x,b],key=lambda v:v['side'])
        ratio=small['side']/large['side']
        turn=angle_difference(small,large)
        if not (.55<=ratio<=.85 and abs(turn)<.09):continue
        delta=(center(small)-center(large))/large['side']
        offsets=normals(large)@delta-(1.-ratio)*apothem(3)
        # Aligned and nearly sharing two support planes, or nested around the same center.
        if np.linalg.norm(delta)>.26 or np.sort(np.abs(offsets))[1]>.115:continue
        w=.5
        return create(small,'between',center(small)*(1-w)+center(large)*w,
                 small['side']*(1-w)+large['side']*w,large['theta']+turn*(1-w),source=large['source'])
    return None

def proposals(menus):
    low=menus['r6'];up=menus['only_upper']
    ref=next((x for x in menus['regular'] if x['method']=='balanced'),None)
    layouts=alternate_menu(low,up,ref,up[0]['source'] if up else 2)
    edge=boundary(low,up);base=layouts['same']
    a=take(low);z=take(up)
    dominant=a['n'] if a else 0
    if not up:edge=False
    both=bool(low and up and a['n']==z['n'])
    def mixed(items):return pack(items+base+low+up)
    def high_items(u,m):
        if not u:return m
        return [take(m)]+only(u,u[0]['n'])[:4]+u[1:]+m[1:]
    high=mixed(high_items(up,low))
    mid=midpoint(low)
    q=base
    if mid and dominant==3 and both:
        q=mixed(only(low,3)[:2]+[z,ref,mid])
    if edge:
        edge3=mixed(low[:2]+up[:3])
        edge4=mixed([a]+up[:4])
        led=mixed([a]+only(up,z['n'])[:3]+only(low,z['n'])[1:2])
    else:edge3=edge4=led=q
    single=layouts['keep'] if not low or (margin(a)>.10 and edge_strength(low)<.70) else low
    return dict(r6=low,unchanged=layouts['keep'],single=single,
                same=base,paired=q,wide=high if edge else q,wide3=edge3,wide4=edge4,led=led,
                high_only=up if edge else q,compact=pack([a,z,ref]+base+up+low,limit=3))
