"""Gate for an already ranked pair of polygon hypotheses. No optimization or scene metadata at inference."""
import numpy as np
clip=lambda x:np.clip(x,0,1)

def scores(z,checks=True):
    n=z['n'];t=z['a3'];q=z['a4'];o=z['r3']
    roof=(o[:,19]+o[:,20]<.80)&(o[:,28]<10)&(o[:,49]>32)
    same=np.linalg.norm(z['oc']-z['fc'],axis=1)<.18*z['s4']
    square_ok=(n==4)&same&(~roof)&(q[:,19]+q[:,20]>.76)&(q[:,28]>6.5)&(q[:,49]<34)
    v4=z['quad'].copy()
    v3=z['tri'].copy()
    relative=z['s']/z['s3']
    if checks:
        v4-=.09*clip((.08-z['gap4'])/.085)+.085*clip((.61-q[:,12])/.1)
        v4-=.12*clip((.4-z['qold'])/.1)+.08*clip((.56-q[:,37])/.1)
        v4=np.where(square_ok,v4,-1.)
        v3-=.09*clip((t[:,50]+1.5*t[:,51]-3)/7)
        v3-=.08*clip((t[:,49]-30)/18)
        v3-=.10*clip((.6-t[:,12])/.1)
        v3-=.08*clip((.065-z['margin'])/.07)
        v3-=.08*clip((.12-z['clear'])/.14)
        v3-=.04*clip((.58-t[:,37])/.08)
        phi=np.arctan2(t[:,4],t[:,3])-np.arctan2(o[:,4],o[:,3])
        agree=(n==3)&(np.cos(3*phi)>.94)&(relative>.72)&(relative<1.35)
        v3+=.075*agree*clip((.14-z['oi'])/.105)*clip((z['qold']-.34)/.14)
        v3-=.15*clip((t[:,50]+t[:,51]-6)/5)
        # A second scale supports the region only if it is well away from a crop,
        # has crossing bars in all three directions and beats competing positions.
        local=clip((.70-z['oi'])/.32)
        border=clip((z['clear']-.03)/.25)
        edge=clip((t[:,12]-.54)/.08)
        cross=clip((t[:,28]-7)/5)
        concur=clip(t[:,64]/.59)*clip(t[:,26]/1.8)
        v3+=.08*local*border*edge*cross*concur*clip((z['margin']-.04)/.06)*clip((t[:,24]-2.)/.85)
        v3-=.065*clip((2.55-t[:,24])/.72)
        v3-=.045*clip((.30-t[:,16])/.10)
        v3-=.055*clip((t[:,50]+t[:,51]-3.2)/2.5)*clip((.75-v3)/.1)
        v3-=.050*clip((.58-t[:,12])/.05)
        v3-=.020*clip((z['oi']-1.)/.5)
        # Extra credit for a chromatic boundary of either sign and evidence
        # of braces. A single high contrast outline is weak evidence for a beam.
        chrom=clip((np.hypot(q[:,41],q[:,42])-16)/12)
        strength=clip((q[:,28]-6)/4)*clip((q[:,20]-.25)/.25)
        v4+=.08*chrom*strength*clip((z['qold']-.41)/.055)*clip((q[:,37]-.53)/.06)
        v4-=.08*clip((.31-q[:,20])/.11)
        v4-=.05*clip((8.-q[:,28])/1.5)
        v4-=.06*clip((q[:,49]-27)/8)*clip((.50-q[:,20])/.25)
        v4-=.145*clip((.315-q[:,16])/.18)
    v3=np.where(z['valid3'],v3,-1.)
    v4=np.where(z['valid4'],v4,-1.)
    # Small, displaced old triangle in the presence of convincing evidence for a much larger frame.
    veto=(n==3)&(relative<.55)&(z['oi']>.18)&(z['rank3']>.665)
    trusted=(z['qold']>=.53)
    if checks:trusted=trusted&~((n==4)&roof)&~veto
    return dict(tri=v3,quad=v4,trust=trusted,roof_veto=(n==4)&roof,scale_veto=veto,ratio=relative)

def apply(z,tt,tq,style='outer',checks=True,cache=None):
    sc=scores(z,checks) if cache is None else cache
    m3=sc['tri']-tt;m4=sc['quad']-tq
    old=sc['trust']&~((m3>=0)&(z['n']==3)&(sc['ratio']<.7)&(z['oi']>.20))
    branch=np.where(old,1,np.where(m3>m4,3,4))
    j3=z['jn'] if style=='none' else np.where(z['valid_'+style],z[style],z['jn'])
    idx=np.where(old,z['old'],np.where(branch==3,j3,z['jq']))
    margin=np.where(old,z['qold']-.53,np.maximum(m3,m4))
    pick=old|(m3>=0)|(m4>=0)
    return dict(idx=idx,accepted=pick,branch=branch,margin=margin,t_score=sc['tri'],q_score=sc['quad'],
                veto=~sc['trust']&(z['qold']>=.53),retained=old)
