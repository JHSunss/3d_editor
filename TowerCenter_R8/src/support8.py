"""Observed two-view support, expressed in the output coordinate system.
These features are deterministic functions of the two images and their calibration."""
import math
from probe8 import anchor,position
from shape7 import angle_difference,margin
LIMIT=99.
def geometric(p,b,pixels_to_metres):
    if b['n']!=p['n']:return (LIMIT,)*5
    x=p['u']-b['u'];y=p['v']-b['v']
    d=math.hypot(x,y)
    angle=abs(angle_difference(b,p));sz=abs(math.log(p['side']/b['side']))
    shape=math.hypot(sz,angle)
    # Dimensionless registration mismatch, persistent across scales.
    return (math.hypot(d/p['side'],.55*shape),d*pixels_to_metres,angle,sz,d/p['side'])
def support(card,observations,f):
    b=card['box'];q=card['result']
    if not q['accepted']:return None
    h=q['hat_h'];s=b['side']*(h+b['source'])/f
    views=[]
    for j,frame in enumerate(observations['frames']):
        projected=anchor(card,j)
        one=s/projected['side']
        group=frame['group']
        di=[geometric(projected,u,one) for u in group] or [(LIMIT,)*5]
        lead=di[0]
        closest=min(di)
        ctr=min((x[1] for x in di if x[2]<.28 and x[3]<.65),default=LIMIT)
        lead_ctr=lead[1] if lead[2]<.28 and lead[3]<.65 else LIMIT
        views.append(dict(ok=bool(frame['ok']),confidence=frame['confidence'],main=lead[0],distance=lead[1],
              angle=lead[2],size=lead[3],head_m=lead_ctr,closest=closest[0],match_m=ctr,nearest_rank=di.index(closest)+1,
              clip=margin(projected),same=bool(group and group[0]['n']==b['n'])))
    u=int(bool(b['source']));src,other=views[u],views[1-u]
    best=lambda dim:min(z[dim]if z['ok'] else LIMIT for z in views)
    info=dict(width=s,rho=(1.-q['ratio'])/max(.002,q['dominant']),strong=best('main'),anchor_m=best('head_m'),
        better=min(x['main'] for x in views),farther=max(x['main'] for x in views),any_m=min(x['head_m']for x in views),
        both_m=max(x['head_m']for x in views),matched_m=max(x['match_m']for x in views),
        near=max(x['closest']for x in views),other_any=other['closest'],other_m=other['match_m'],
        low_margin=views[0]['clip'],up_margin=views[1]['clip'],own_margin=src['clip'],
        votes=sum(t['ok'] for t in views),agree_type=sum(t['ok'] and t['same'] for t in views),
        own=src['main'],opp=other['main'],source_ok=src['ok'],other_ok=other['ok'],
        lead_same=sum(t['same'] for t in views),main_angle=min(x['angle']for x in views),
        src_conf=src['confidence'],opp_conf=other['confidence'],short=bool(b['n']==3),
        x=q['ex'],y=q['ey'],height=h,corr=q['score'],gap=q['gap'],edge=q['gradient'],
        rank=b['rank'],side=b['side'],theta=b['theta'],n=b['n'],origin=b['source'],method=b['method'],reason=q['reason'])
    return info
def norm(a,b):return math.hypot(a['x']-b['x'],a['y']-b['y'])
def annotate(obs,f):
    ls=[]
    for c in obs['cards']:
        s=support(c,obs,f)
        if s is not None:ls.append(s)
    for x in ls:
        mates=[a for a in ls if a['n']==x['n']and norm(x,a)<=.25]
        x.update(mates=len(mates),two=any(a['origin']!=x['origin'] for a in mates),
                 mates_head=min(a['strong']for a in mates),mates_ctr=min(a['anchor_m']for a in mates))
    return ls
