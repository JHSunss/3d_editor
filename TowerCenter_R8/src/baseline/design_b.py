"""Fixed R7 candidate budget. Each menu has up to five options in total."""
from roster7 import compare
from design_a import setup_menu
from families7 import options
from shape7 import margin
from allocation7 import edge_strength
from partial7 import overlap_rule
from recovery7 import rule,audit_partial

def inputs_b():
    return ['base7.py','design_a.py','design_b.py','families7.py','shape7.py','layout7.py','allocation7.py','roster7.py',
        'match7.py','transfer7.py','partial7.py','recovery7.py','witness7.py','study7.py','api7.py','lock_b.py']

def from_first(low):
    first=setup_menu(low)
    prior=first['r6']
    if not prior:return []
    danger=any(q['side']>=.24*1080 and margin(q)<.45 for q in prior)
    if danger or margin(prior[0])<=.10 or edge_strength(prior)>=.70 or prior[0]['n']!=3:return prior
    return first['regular']

def build(lower,x,upper,y,dz=2):
    low=options(lower,x)
    early=from_first(low)
    variant=compare(setup_menu(low,options(upper,y),dz))
    assert early==variant['oneB']
    return {'r6':low['r6'],'single':early,'paired':variant['highPriority']}

def screen(policy,b,pred,dz,support=None):
    if policy in ('r6','single'):return pred
    return rule(b,pred,dz,support or {})
