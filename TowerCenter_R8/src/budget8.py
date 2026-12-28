"""Interpretable selection baselines. All functions work on measured support only.
No lookup of original file name, site, true outline or camera pose."""
import math
def dist(a,b):return math.hypot(a['x']-b['x'],a['y']-b['y'])
def compatible(a,b,t=.25):
    return a['n']==b['n'] and dist(a,b)<=t
def outline(a,b):
    if a['n']!=b['n']:return 99.
    n=a['n'];factor=.5/math.sin(math.pi/n)
    r=a['width']*factor;s=b['width']*factor
    t=math.remainder(a['theta']-b['theta'],2*math.pi/n)
    return math.sqrt(dist(a,b)**2+(r-s)**2+2*r*s*(1.-math.cos(t)))
def agreement(a):
    # A proposal independently aligned with another frame's edge has more support.
    return .55*max(0.,1.-a['other_any']/.22)+.45*max(0.,1.-a['other_m']/.25)
def strength(a):
    return (1.3*(a['anchor_m']<=.20)+.60*(a['both_m']<=.24)+.45*(a['two'])+
            .18*min(3,a['mates'])+.62*agreement(a)+.32*a['corr']+.15/(a['rank']**.5))
def simple(a,variant):
    if variant=='clear':return True
    if a['rho']<1.4:return False
    if variant=='depth':return True
    if variant=='strict':return a['both_m']<=.20 and a['agree_type']==2
    if variant=='lead':return a['anchor_m']<=.25
    if a['anchor_m']<=.30:return True
    if a['votes']==0 and a['near']<=.20 and a['matched_m']<=.20 and a['corr']>=.5:return True
    if variant=='two':return False
    if a['origin'] and a['low_margin']<0 and a['any_m']<=.25 and a['mates']>=2:return True
    return False
def unique(pool):
    if not pool:return []
    lead=max(pool,key=strength)
    return [x for x in pool if compatible(lead,x)]
def costs(pool):
    out={}
    for x in pool:
        # Centrality of the observed polygon among proposals for one axis.
        terms=[min(.36,outline(x,y))for y in pool if x!=y]
        spread=sum(terms)/max(1,len(terms))
        out[x['rank']]=spread
    return out
def order(pool,name):
    if name=='original' or len(pool)<=1:return pool
    if name=='strength':return sorted(pool,key=strength,reverse=True)
    cost=costs(pool)
    if name=='medoid':return sorted(pool,key=lambda a:cost[a['rank']])
    if name=='balance':
        return sorted(pool,key=lambda a:cost[a['rank']]-.08*int(a['method']=='balanced')-.055*agreement(a)+.01*a['rank'])
    if name=='head':
        return sorted(pool,key=lambda a:(a['method']!='balanced',a['rank']))
    if name=='match':
        return sorted(pool,key=lambda a:(.4*cost[a['rank']]-.09*agreement(a)+.02*a['rank']-.075*int(a['method']=='balanced')))
    raise ValueError(name)
def choose(pool,variant='clip',ranker='balance',max_count=5,cluster=True,spacing=0.):
    accepted=[x for x in pool if simple(x,variant)]
    if cluster:accepted=unique(accepted)
    display=[]
    for a in order(accepted,ranker):
        if all(outline(a,b)>=spacing for b in display):display.append(a)
        if len(display)==max_count:break
    return display
