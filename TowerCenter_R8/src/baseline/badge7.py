"""Secondary screening of an unverified top suggestion.
This indicator never authorizes a flight or takes the place of a valid human selection.
It can be tested without any reference coordinates.
"""
from support7 import evidence

def indicator(record):
    if not record.get('accepted',False):return 'unavailable'
    if not record.get('detected',False):return 'insufficient'
    if not record['same'] or record['fit']>=.20:return 'disagreement'
    if record['relative_depth']<1.4:return 'background'
    if record['base_gate'] and record['other_gate']:return 'corroborated'
    if record['base_gate'] or record['other_gate']:return 'one_view'
    return 'weak'

def corroborate(low,high,selected,measurement,principal,f,z):
    fields=evidence(low,high,selected,measurement,principal,f,z)
    status=indicator(dict(**fields,accepted=measurement['accepted']))
    return status,fields
