"""Export representative positives, failures, unsafe controls and a reproducible sample set."""
from base8 import *
from brief8 import ledger
from review8 import source,spec
from fresh8 import aligned_pair
from ground8 import projection
from shape7 import polygon
import shutil
sys.path.insert(0,str(ROOT))
from pair import image_url
EX=[
 ('main','v','z8006','同一机位的高斯图'),
 ('main','b','z8006','同一机位的 BIM 图'),
 ('main','b','z8134','横移使局部尺度失准'),
 ('main','f','z8031','首帧截掉顶部围梁'),
 ('main','f','z8177','远处三角结构排在第二位'),
 ('main','f','z8107','单个小框压过两次观测'),
 ('main','b','z8010','提前排除匹配失败的选项'),
 ('main','t','z8060','筛选损失了正确选项'),
 ('border','f','e8055','重新检查未展示的轮廓'),
 ('border','t','e8069','边缘条件仍有超差风险'),
 ('transfer','V8-T4-22','u1','新布局出现相同尺度冲突'),
 ('transfer','V8-M1-05','u0','单管塔的横杆组成假轮廓'),
 ('blank','v','n8000','目标不在两幅图中')]
def paths(case,a,i):
    if case=='transfer':return [C/'native'/case/a/i/(s+'.jpg')for s in ('base','up')]
    return [path8(case,a,i,t)for t in [0,2]]
def run():
    by={}
    for case in dict.fromkeys(q[0]for q in EX):
        wanted={(a,i)for c,a,i,x in EX if c==case}
        pos={(a,q['id']):(q,v)for a,q,v,family in source(case)if (a,q['id'])in wanted}
        for r in ledger(case):
            k=r['arm'],r['id']
            if k in wanted:by[case,*k]=(r,*pos[k])
    figures=[];data=[]
    for j,(case,a,i,caption)in enumerate(EX,1):
        r,q,v=by[case,a,i]
        first,upper=paths(case,a,i)
        folder=ROOT/'samples'/f'{j:02d}_{a}_{i}';folder.mkdir(parents=True,exist_ok=True)
        for old,n in [(first,'first'),(upper,'upper')]:
            shutil.copyfile(old,folder/(n+'.jpg'))
        b=[x for x in r['menus']['r8b']if r['cards'][x-1]['eligible']]
        click=r['menus']['r8b'].index(b[0])+1 if b else 0
        save(folder/'request.json',dict(cx=U,cy=V,focal=F,rise=2,mode='aligned',select=click))
        labels=[]
        for k in [0,2]:
            pts,o=projection(q,v,k,q['shift'] if k else [0.,0.])
            labels.append(dict(corners=pts,center=o) if v else {})
        save(folder/'reference.json',r)
        urls=[image_url(pic(p),1248,91)for p in [first,upper]]
        compact=[]
        for ca in r['cards']:
            z=ca['box'];m=ca['measurement']
            row=dict(rank=z['rank'],src=int(bool(z['source'])),corners=polygon(z),center=[z['u'],z['v']],n=z['n'],
                reason=ca['reason'],accepted=ca['accepted'],ok=ca['eligible'],err=ca['error_m']if ca['accepted']else None,
                correct=ca['correct_type'],rho=ca['features'].get('rho'))
            if ca['accepted']:row.update(est=[m['ex'],m['ey']])
            compact.append(row)
        figures.append(dict(case=case,arm=a,id=i,title=caption,ref=labels,items=compact,menus={k:r['menus'][k]for k in ['r7','r8','r8b']},images=urls,
                 h=q['h'],offset=q['offset'],target=r['n'],note=r.get('consensus')))
        data.append(dict(sample=j,folder=folder.name,case=case,arm=a,id=i,title=caption,choice=click,
             n=len(r['menus']['r8b']),sha_first=sha(first),sha_upper=sha(upper)))
    table(ROOT/'samples/manifest.csv',data)
    save(C/'exhibits.json',figures)
    print(len(data),'sample pairs',flush=True)
    # The stop positions plotted in the report come from the R1 retained-stations ledger.
    for name in ['BlockR_117','BlockR_127']:
        path=P/'BlockR_OrbitLab'/'data'/(name+'.csv')
        ls=rows(path)
        table(ROOT/'evidence'/(name+'.csv'),[{k:r[k]for k in ('frame','ring','position','keep')}for r in ls])
if __name__=='__main__':run()
