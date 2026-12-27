"""Verify R5 by replay on the same pixels. Isolate archived results as retrospective data."""
from base6 import *
from r5model import locate5,accept
def build():
    for name in ['vision5','joint5','twoheight','rim']:
        assert sha(ROOT/'reference'/(name+'.py'))==sha(R5/'src'/(name+'.py'))
    scores=rows(R5/'results/motion.csv')
    gt={(q['arm'],q['id'],q['kind']):q for q in scores}
    out=[]
    verify=[]
    for a in ARMS:
        save(A/f'old_clicks_{a}.json',clicks('old',a))
        for j,r in enumerate(plan('old')):
            i=r['id'];b=clicks('old',a).get(i)
            if b is None:continue
            for cm in [15,0]:
                for dz in [2,5]:
                    kind=('drift' if cm else 'still')+str(dz)
                    row=gt[a,i,kind[:-1]+'_B'+str(dz)]
                    q=read(R5/'cache'/'repeat_motion'/a/i/(kind+'.json'))
                    assert accept(q)==q['accepted']==(row['accepted']=='True')
                    assert abs(q['ratio']-float(row['scale']))<1.e-8
                    assert abs(math.dist([q['ex'],q['ey']],[float(row['truth_x']),float(row['truth_y'])])-float(row['error_m']))<1.e-6
                    if cm and (row['status']=='wrong' or j%37==0):
                        x=locate5(pic(viewpath('old',a,i)),pic(viewpath('old',a,i,cm,dz)),b,PP,F,dz)
                        assert x['accepted']==q['accepted'] and abs(x['ratio']-q['ratio'])<1e-7,(a,i,x,q)
                        verify.append(dict(arm=a,id=i,cm=cm,dz=dz,ref=row['status'],delta=x['ratio']-q['ratio']))
                    move=q.pop('est_move')
                    out.append(dict(arm=a,id=i,cm=cm,dz=dz,**q,move_x=move[0],move_y=move[1],ref=row['status'],error=float(row['error_m'])))
        print('checked',a,len(out),len(verify),flush=True)
    table(D/'archive.csv',out);table(D/'replayed.csv',verify)
    save(A/'old.json',dict(poses=plan('old'),prior=src_hashes([R5/'results/motion.csv',R5/'design/clicks_test.json',R5/'design/perturb.json',R5/'design/replicate_motion.json'])))
    from collections import Counter
    print(Counter((q['cm'],q['dz'],q['ref']) for q in out))
if __name__=='__main__':build()
