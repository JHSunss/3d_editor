"""Development round 3. Candidate allocation using measured geometry only."""
from allocation7 import *
from design_a import setup_menu

def near_head(items):
    if not items:return []
    leader=items[0]
    compatible=[];other=[]
    for q in items[1:]:
        d=math.dist(center(q),center(leader))/leader['side']
        ratio=q['side']/leader['side']
        if q['n']==leader['n'] and .52<ratio<1.75 and d<.55 and abs(angle_difference(q,leader))<.24:compatible.append(q)
        else:other.append(q)
    return [leader]+compatible+other

def compare(menus):
    m,u=menus['r6'],menus['only_upper']
    v=proposals(menus)
    edge=boundary(m,u)
    low=take(m);upper=take(u)
    ref=next((q for q in menus['regular'] if q['method']=='balanced'),None)
    l=near_head(m);h=near_head(u)
    def top(ls):return pack(ls+v['same']+m+u)
    proposed=v['paired']
    out={'r6':m,'oneA':v['single'],'pairedA':v['wide']}
    # A large contour near an image edge can be the only complete geometric suggestion.
    danger=any(q['side']>=.24*1080 and margin(q)<.45 for q in m)
    out['oneB']=m if danger else v['single']
    ring=midpoint(m)
    # If a same-orientation inner line is observed in the complete lower picture,
    # reserve one choice for the common outline between the nested hypotheses.
    same=low is not None and upper is not None and low['n']==upper['n']==3
    lower_small=ring and ring['side']<low['side']
    if same and not edge:
        nl=only(l,3);nh=only(h,3)
        q=top(nl[:2]+[upper,ref]+([ring] if lower_small else nh[1:2]))
    else:q=v['same']
    # For an edge case retain the lead lower suggestion and four predominantly upper options.
    if edge:
        order=only(h,upper['n']) if upper else []
        backup=[x for x in l[1:] if x['n']==low['n'] and .77<x['side']/low['side']<1.6 and
               np.linalg.norm(center(x)-center(low))<.40*low['side'] and margin(x)<.12] if low else []
        q=top([low]+order[:3]+backup+order[3:]+h[1:])
        anchor=top(order[:1]+[low]+order[1:3]+backup+order[3:]+h[1:])
        out['edgeFirst']=top(order[:4]+[low]+backup+h[1:])
    else:
        anchor=q
        out['edgeFirst']=q
    out['main']=q;out['highPriority']=anchor
    # Change order only. Disagreements indicate dependence on the simulated operator.
    out['reversed']=pack(q[::-1])
    return out

def build_b(im,x,high,y,dz):
    return compare(setup_menu(options(im,x),options(high,y),dz))
