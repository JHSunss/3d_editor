"""Post-estimation diagnostics. Reuse the estimated motion, never the reference shift.
Compare the original 1-D R5 strip rule with R6 image features and confidence checks.
"""
from base6 import *
from jobs6 import pair_input,folder,verify_lock
from twoheight import locate
from score6 import base,add,summarize,summary
def produce(batch,part,arms):
    verify_lock(batch,part)
    for a in arms:
        menu=clicks(part,a);src=folder(batch,part,'main','r6',a)
        out=[];st=time.perf_counter()
        for j,r in enumerate(plan(part),1):
            uid=r['id'];b=menu.get(uid)
            if not b:
                for dz in [2,5]:out.append(add(base(part,a,r,15,dz,'original','main','line'),None))
                continue
            im=pic(viewpath(part,a,uid))
            for field in read(src/(uid+'.json')):
                dz=int(field['dz'])
                if 'move_x' in field:
                    x,y=pair_input(part,a,uid,15,dz,'original',im)
                    v=np.array([field['move_x'],field['move_y']])
                    pred=locate(x,y,b,PP,F,dz,v)
                    pred.update(move_x=v[0],move_y=v[1],click_u=b['u'],click_v=b['v'],reason='accepted' if pred['accepted'] else 'line_gate')
                else:pred=dict(accepted=False,reason='no_motion')
                out.append(add(base(part,a,r,15,dz,'original','main','line'),pred))
            if j%60==0:print(part,a,j,round(time.perf_counter()-st,2),flush=True)
        save(C/'line'/part/(a+'.json'),out)
        print('one-band complete',part,a,len(out),round(time.perf_counter()-st,2),flush=True)
def combine(parts):
    out=[q for part in parts for a in ARMS for q in read(C/'line'/part/(a+'.json'))]
    assert len(out)==1728*len(parts)
    table(D/'line.csv',out);table(D/'line_summary.csv',summary(out))
def usage():
    if sys.argv[1]=='finish':combine(sys.argv[2:])
    else:produce(sys.argv[1],sys.argv[2],sys.argv[3:] or ARMS)
if __name__=='__main__':usage()
