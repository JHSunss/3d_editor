"""Deterministic layout alternatives for the R7 shortlists.
One decision is permitted. All input geometry is measured in the images themselves.
"""
from shape7 import *
from families7 import options
from design_a import elevate

def only(xs,n):return [x for x in xs if x['n']==n]
def take(items):return items[0] if items else None

def alternate_menu(low,upper,ref,dz=2):
    """Keep a maximum of five cards. Model identity is deliberately not an input."""
    out={}
    up=[elevate(x,dz) for x in upper]
    high=take(up)
    leader=take(low)
    primary=leader['n'] if leader else None
    both=bool(leader and high and primary==high['n'])
    triL=only(low,3);sqL=only(low,4);triH=only(up,3);sqH=only(up,4)
    def show(items):return pack(items+low+up)
    def single(items):return pack(items+low)
    # Preserve credible competing squares. An inward hypothesis is an addition only in
    # the triangular family where it has demonstrated value in development.
    out['keep']=single(low if primary!=3 else low[:4]+[ref])
    out['base']=show(low[:3]+[high,ref])
    if both and primary==4:
        order=sqL[:3]+[high]+sqL[3:]+sqH[1:]+triL
        arms=order
    elif both and primary==3:
        order=triL[:2]+[high,ref]+triH[1:2]
        arms=triL[:2]+[high,ref]+sqL[:1]
    else:
        order=low[:3]+[high]+(sqL if primary==4 else [ref])
        arms=order
    out['same']=show(order)
    out['mixed']=show(arms)
    out['slot']=show(([leader,high]+sqL[1:4]+sqH[1:]) if both and primary==4 else low[:3]+[high,ref])
    # Strong perspective or an outline at the border: favor higher-view alternatives.
    border=leader is not None and margin(leader)<.12
    out['border']=show(low[:2]+up[:3] if border else arms)
    out['joint_polar']=show((triL[:2]+[high]+triH[1:2]+[ref]) if both and primary==3 else order)
    out['reduced']=pack([leader,high,ref]+low[1:]+up[1:],limit=3)
    return out

def from_a(menu):
    low=menu['r6'];high=menu['only_upper']
    fitted=next((x for x in menu['regular'] if x['method']=='balanced'),None)
    return alternate_menu(low,high,fitted)
