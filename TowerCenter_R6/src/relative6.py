"""Supplementary check from the later station. The registered target is expressed w.r.t.
the first observation; subtract the inferred camera motion to use it w.r.t. the second."""
from base6 import *
from web6 import data
def main():
    from score6 import groups,split
    items=[]
    for row in data('scores'):
        if row['mode']!='main':continue
        q=dict(row)
        if row['offered'] and row['move_x'] is not None:
            target=[row['truth_x']-row['expected_dx'],row['truth_y']-row['expected_dy']]
            est=[row['ex']-row['move_x'],row['ey']-row['move_y']]
            q['error']=math.dist(est,target)
            if q['accepted']:q['status']='hit' if q['error']<=.5+1e-9 else 'wrong'
        items.append({k:v for k,v in q.items() if v is not None})
    tab=groups(list(split(items)),['part','dz','version','view'])
    table(D/'second_origin.csv',tab)
    for t in tab:
        if t['view']=='all' and t['part']=='test':print(t['dz'],t['version'],t['hit'],t['wrong'],t['p90'],t['maximum'])
if __name__=='__main__':main()
