"""R8-B. Protect cross-view agreement from an isolated foreground-scale peak.
Use the same acquired images, internal measurements and pixel geometry as R8-A.
This module is independent of test labels. It does not create new coordinates.
"""
import math
from center8 import observations,complete,enrich,need_search,expand,filter_pool,signals,shortlist,confirm
from budget8 import outline,dist
def linked(x,y):
    # Independent image detections, same shape, compatible scale, centre and pose.
    return (bool(x['origin'])!=bool(y['origin']) and x['n']==y['n'] and
            min(x['rho'],y['rho'])>=1.40 and abs(math.log(x['rho']/y['rho']))<=.03 and
            dist(x,y)<=.12 and outline(x,y)<=.20)
def reconcile(g):
    five=[x for x in g if x['rank']<=5]
    eligible=[x for x in five if x['source_ok'] and x['other_ok'] and x['own']<.001 and
              x['opp']<=.15 and x['both_m']<=.15 and x.get('boundary',0)>=.35]
    agree=[(x,y) for x in eligible for y in eligible if x['origin']==0 and linked(x,y)]
    if not agree:return g,None
    x,y=max(agree,key=lambda pair:min(q['rho'] for q in pair))
    rho=math.sqrt(x['rho']*y['rho'])
    higher=[q for q in g if q['rho']>rho/.94]
    if not higher:return g,None
    if any(linked(p,q)for p in higher for q in higher):return g,None
    info=dict(votes=[x['rank'],y['rank']],scale=rho,removed=[q['rank'] for q in higher])
    return [q for q in g if q['rho']<=rho/.94],info
def revise(g):
    revised,info=reconcile(g)
    return shortlist(revised),info
def prepare_full(first,upper,pp,f,rise):
    obs=observations(first,upper,pp,f,rise)
    enrich(first,upper,obs)
    base=filter_pool(signals(obs,f))
    more=expand(first,upper,obs,pp,f,rise)if len(obs['cards'])==5 and need_search(base)and not any(x['low_margin']<0 for x in base)else []
    cards,g=complete(obs,more,f)
    options,info=revise(g)
    return [cards[x['rank']-1]for x in options],info,obs,more
def prepare(first,upper,pp,f,rise):
    return prepare_full(first,upper,pp,f,rise)[0]
