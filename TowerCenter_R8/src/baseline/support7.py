"""Image-only corroboration diagnostics. No world dimensions, model identity or correct-click labels."""
import numpy as np
import math
from score4 import rank,centers,size
from policy4 import apply
from shape7 import shape,center,angle_difference
from menu5 import make_menu

def strongest(x):
    z=rank(x[None],w=1920,h=1080);answer=apply(z,tt=.64,tq=.60)
    idx=int(answer['idx'][0])
    menu=make_menu(x)
    if not menu:return None,{},[]
    lead=menu[0]
    assert lead['index']==idx
    v=x[idx]
    data=dict(accepted4=bool(answer['accepted'][0]),support4=float(answer['margin'][0]),quality=float(lead['rating']),
        avg=float(v[12]),weak=float(v[13]),broad=float(v[16]),core=float(v[18]),axis2=float(v[19]),axis4=float(v[20]),
        dense=float(v[23]),rep=float(v[24]),repeated=float(v[26]),cross=float(v[28]),chroma=float(v[30]),
        uniform=float(v[36]),sym=float(v[37]),cohere=float(v[39]),contrast=float(v[43]),
        weak_metal=float(v[47]),evidence=float(v[64]),angle_coverage=float(v[70]))
    return lead,data,menu

def compare_shapes(p,q):
    if q['n']!=p['n']:return 999.,999.,999.
    d=math.dist(center(p),center(q))/p['side']
    r=q['side']/p['side']
    theta=abs(angle_difference(p,q))
    return float(d),abs(math.log(r)),theta

def evidence(x1,x2,clicked,pred,pp,f,dz):
    first=strongest(x1);high=strongest(x2)
    primary,other=(first,high) if not clicked.get('source') else (high,first)
    if not primary[0] or not other[0] or 'ratio' not in pred:return dict(detected=False)
    k=pred['ratio'];e=np.array([pred['fx0'],pred['fy0']])
    factor=(1./k) if clicked.get('source') else k
    c=e+(center(clicked)-e)*factor
    projected=dict(clicked,u=c[0],v=c[1],side=clicked['side']*factor)
    matches=[]
    for b in other[2]:
        d,s,a=compare_shapes(projected,b)
        err=math.sqrt(d*d+.36*(s*s+a*a))
        matches.append((err,d,s,a,b['rank']))
    best=min(matches)
    # A consistency indication must test actual independent observations, not a re-projection alone.
    p=primary[1];q=other[1]
    same=primary[0]['n']==other[0]['n']==clicked['n']
    main=matches[0]
    foreground=float((1.-k)/max(.002,pred['dominant']))
    out=dict(detected=True,same=same,n=clicked['n'],size=clicked['side'],rank_quality=p['quality'],pair_q=min(p['quality'],q['quality']),
        base_gate=p['accepted4'],other_gate=q['accepted4'],min_margin=min(p['support4'],q['support4']),max_margin=max(p['support4'],q['support4']),
        fit=main[0],center_disagreement=main[1],size_disagreement=main[2],angle_error=main[3],
        closest=best[0],matching_rank=best[4],relative_depth=foreground,
        score=pred.get('score',0.),gap=pred.get('gap',0.),edge_vote=pred.get('vote',0.),correlation=pred.get('gradient',0.))
    for name in ['avg','weak','broad','core','axis2','axis4','dense','rep','repeated','cross','chroma','uniform','sym','cohere','contrast','weak_metal','evidence','angle_coverage']:
        out['min_'+name]=min(p[name],q[name])
        out['max_'+name]=max(p[name],q[name])
    return out
