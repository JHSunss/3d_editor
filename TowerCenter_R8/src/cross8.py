"""Like-for-like replay. Image-error equivalents (R3/R4) are kept distinct from
metric two-image estimates (R5/R6/R7/R8). No R1 or R2 pseudo-positions are created.
"""
from base8 import *
from protocol8 import locked
from score4 import rank,centers
from policy4 import apply
from guard_infer import veto
from detector import choose
from menu5 import make_menu
from r5model import locate5
from final6 import locate
from shape7 import shape
from ground8 import label,truth_xy
def image_decision(a):
    mask=a[:,0]>0
    if not mask.any():return [dict(accepted=False,guard=0),dict(accepted=False,guard=0)]
    raw=a[mask,:60]
    old=choose(raw,W,H)
    first=dict(accepted=bool(old['quality']>=.53),u=old['u'],v=old['v'],n=old['order'],guard=0)
    z=rank(a[None],w=W,h=H)
    m=apply(z,tt=.64,tq=.60)
    b=a[int(m['idx'][0])]
    ok=bool(m['accepted'][0])
    flag=int(veto(b[None],m['branch'],W,H)[0])if ok else 0
    second=dict(accepted=ok and not flag,u=float(centers(b)[0]),v=float(centers(b)[1]),n=int(b[6]),guard=flag)
    return first,second
def check_history():
    locked()
    assert sha(ROOT/'src/guard_infer.py')==sha(R4/'src/guard_infer.py')
    old={(r['arm'],r['id']):r for r in rows(R4/'results/scores.csv')if r['split']=='repeat'}
    stats=[]
    for a in ARMS:
        key='s'+a;p=R4/'cache/array_basic'
        bank=read(p/(key+'.json'))
        x=np.load(p/(key+'.npy'),mmap_mode='r')
        y=np.load(p/(key+'_peers.npy'),mmap_mode='r')
        n=cnt3=cnt4=0
        for j,q in enumerate(bank):
            if not q['id'].startswith('zp'):continue
            r=old[key,q['id']];r3,r4=image_decision(np.column_stack((x[j],y[j])))
            for v,ref,col in [(r3,'s3','3'),(r4,'sg','4')]:
                assert v['accepted']==(r[ref]!='reject'),(key,q['id'],ref,r[ref],v)
                if v['accepted']:
                    assert math.hypot(v['u']-float(r['x'+col]),v['v']-float(r['y'+col]))<.001
            n+=1;cnt3+=r3['accepted'];cnt4+=r4['accepted']
        assert n==216
        stats.append(dict(arm=a,count=n,accepted3=cnt3,accepted4=cnt4,matching_decisions=2*n))
        print(stats[-1],flush=True)
    table(D/'replay_checks.csv',stats)
def cross_one(q,a):
    i=q['id'];t=truth_xy(q);v=verts(a)
    x=np.load(features8('main',a,i),allow_pickle=False)
    z0=dict(arm=a,id=i,h=q['h'],r=q['offset'],truth_x=t[0],truth_y=t[1],gt_u=q['gt_u'],gt_v=q['gt_v'],n=len(v))
    out=[]
    for k,item in enumerate(image_decision(x),3):
        err=math.hypot(item['u']-q['gt_u'],item['v']-q['gt_v'])*q['h']/F if item['accepted'] else None
        status='rejected' if err is None else 'hit' if err<=.500000001 and q['in_frame'] else 'wrong'
        out.append(dict(z0,version=k,kind='image_equivalent',accepted=item['accepted'],status=status,error_m=err,
            guard=item['guard'],u=item.get('u'),v=item.get('v'),candidate_type=item.get('n')))
    # Keep the identical R5/R6 lower-only menu and one simulated choice.
    low=make_menu(x)
    b=next((x for x in low if label(q,v,dict(x,source=0))['eligible']),None)
    if b is not None:ims=[pic(path8('main',a,i,tag))for tag in [0,2]]
    for k,fn in [(5,locate5),(6,locate)]:
        row=dict(z0,version=k,kind='metric_origin1')
        if b is None:out.append(dict(row,accepted=False,status='missing',error_m=None,reason='missing'));continue
        pos=fn(*ims,shape(b),PP,F,2.)
        ok=pos['accepted'];err=math.dist(t,[pos['ex'],pos['ey']]) if ok else None
        out.append(dict(row,accepted=ok,status='rejected'if not ok else 'hit'if err<=.500000001 else 'wrong',
             error_m=err,reason=pos.get('reason','accepted'if ok else 'registration'),rank=b['rank'],candidate_type=b['n'],
             u=b['u'],v=b['v'],ex=pos.get('ex'),ey=pos.get('ey')))
    return out
def run(arms):
    locked()
    assert (D/'replay_checks.csv').exists()
    for a in arms:
        st=time.perf_counter();out=[]
        for j,q in enumerate(poses8('main'),1):
            p=C/'cross'/a/(q['id']+'.json')
            if not p.exists():save(p,cross_one(q,a))
            out.extend(read(p))
            if j%54==0 or j==1:print('replay',a,j,round(time.perf_counter()-st,1),flush=True)
        table(C/('cross_'+a+'.csv'),out)
def collect():
    out=[s for a in ARMS for q in poses8('main') for s in read(C/'cross'/a/(q['id']+'.json'))]
    assert len(out)==3456
    table(D/'replay_r3_r6.csv',out)
    print(Counter((s['version'],s['status']) for s in out))
if __name__=='__main__':
    if sys.argv[1]=='verify':check_history()
    elif sys.argv[1]=='collect':collect()
    else:run(sys.argv[1])
