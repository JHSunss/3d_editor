"""An evidence check per candidate, before the operator sees the list.
The geometric reference is deliberately absent. All thresholds are engineering
parameters; none is a probability or identifies a tower or customer site."""
from budget8 import agreement,outline
from support8 import annotate

def signals(obs,f):
    ls=annotate(obs,f)
    for r in ls:r.update(obs['cards'][r['rank']-1].get('lines',{}))
    return ls
def foreground(g,near_fraction=.94):
    if not g:return []
    threshold=max(1.40,near_fraction*max(z['rho']for z in g))
    return [x for x in g if x['rho']>=threshold]
def tracks(c):
    return c['anchor_m']<=.33
def clipped(c):
    if not c['origin'] or c['low_margin']>=0:return False
    return c['any_m']<=.45 or (c['reason'] in ('partial','corners')and not c['votes'])
def outline_agrees(x,minline=.40):
    return x['near']<=.30 and x['matched_m']<=.25 and x['corr']>=.50 and x.get('boundary',0)>=minline
def credibility(x):
    return (tracks(x)+clipped(x)+.45*x['two']+.22*x['mates']+.40*agreement(x)+.30*x['corr']+.50*x.get('boundary',0))
def filter_pool(g,minline=.40):
    tab=foreground(g)
    preferred=[x for x in tab if tracks(x) or clipped(x)]
    viable=preferred or [x for x in tab if outline_agrees(x,minline)]
    if not viable:return []
    winner=max(viable,key=credibility)['n']
    return [x for x in viable if x['n']==winner]
def need_search(base):
    if not base:return True
    if not any(tracks(c)for c in base):return True
    return len(base)<3 and not any(x['method']=='balanced' for x in base)
