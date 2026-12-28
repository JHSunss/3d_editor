"""R8. Offline two-view shortlist. No dependency on simulation tables or site labels.
Call prepare() with calibrated, aligned frames, then confirm() at most once in the UI.
All accepted positions are relative to the first camera (right, down), in metres.
"""
from pathlib import Path
import math
from probe8 import observations,position
from pool8 import foreground,tracks,filter_pool,clipped,need_search,signals,agreement,outline
from retry8 import expand
from contour8 import contour
from budget8 import dist

def supported(g):
    """Use the original five as the first pass, then independent hypotheses only
    for a sparse or weak region. Never displace the initial target to add another.
    """
    base=filter_pool([a for a in g if a['rank']<=5])
    if any(x['low_margin']<0 for x in base):return base,True
    out=list(base)
    for x in filter_pool(g):
        if x['rank']<=5 or x.get('boundary',0)<.45:continue
        if out and not any(x['n']==y['n'] and dist(x,y)<.25 for y in out):continue
        out.append(x)
    return out,False
def quality(x):
    return x['boundary']+.10*agreement(x)+.045/x['rank']
def shortlist(g,mode='r8',gap=.08,limit=4):
    if mode=='foreground':return [x for x in g if x['rank']<=5 and x['rho']>=1.40]
    if mode=='plane':return foreground([x for x in g if x['rank']<=5])
    if mode=='preview':return filter_pool([x for x in g if x['rank']<=5])
    if mode=='basic':g=[x for x in g if x['rank']<=5]
    if mode not in ('r8','basic','retain','pool'):raise ValueError(mode)
    pool,is_clipped=supported(g)
    if mode=='pool':return pool
    if not pool:return []
    if is_clipped:return pool[:limit]
    best=max(x['boundary'] for x in pool)
    if mode!='retain':pool=sorted(pool,key=quality,reverse=True)
    visible=[]
    for x in pool:
        if x['boundary']<best-gap:continue
        if any(outline(x,q)<.04 for q in visible):continue
        visible.append(x)
        if len(visible)>=limit:break
    return visible
def enrich(first,upper,z):
    for c in z['cards']:
        q=c['result']
        if q['accepted'] and (1.-q['ratio'])/max(.002,q['dominant'])>=1.40 and 'lines' not in c:
            c['lines']=contour(first,upper,c)
def complete(obs,more,f):
    old=signals(obs,f)
    n=len(obs['cards'])
    cards=obs['cards']+more
    if more:
        assert n<=5
        new=[x for x in signals(dict(obs,cards=cards),f) if x['rank']>n]
    else:new=[]
    return cards,old+new
def selected(obs,more,f,mode='r8'):
    cards,g=complete(obs,more,f)
    return [cards[x['rank']-1] for x in shortlist(g,mode)]
def prepare(first,upper,pp,f,rise):
    obs=observations(first,upper,pp,f,rise)
    enrich(first,upper,obs)
    base=filter_pool(signals(obs,f))
    more=expand(first,upper,obs,pp,f,rise) if len(obs['cards'])==5 and need_search(base) and not any(x['low_margin']<0 for x in base) else []
    return selected(obs,more,f)
def confirm(items,choice):
    """One-based display order. A zero choice explicitly declines all suggested targets."""
    if choice==0:return None
    if not isinstance(choice,int) or choice<1 or choice>len(items):raise ValueError('Invalid visible choice')
    z=items[choice-1]['result']
    if not z['accepted']:return None
    return dict(first=[z['ex'],z['ey']],upper=[z['ex']-z['move_x'],z['ey']-z['move_y']],height=z['hat_h'])
