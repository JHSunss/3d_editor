"""Only R7 archive material is used for development observations."""
from dev8 import *
from contour8 import contour
from support8 import annotate
def contour_sample(part,arms,mode='weak',tag=2):
    started=time.perf_counter();count=0;num=0
    for a in arms:
        for q in devposes(part):
            i=q['id']
            if not dev_path(part,a,i,tag).exists():continue
            obs=devread(part,a,i,tag)
            score=annotate(obs,F)
            if not score:continue
            top=max(x['rho']for x in score)
            if mode=='weak' and any(x['anchor_m']<=.33 and x['rho']>=max(1.4,.94*top) for x in score) and a not in ['S03','S07']:
                continue
            p=C/'lines'/part/str(tag)/a/(i+'.json')
            if p.exists():continue
            pair=None;out={}
            for x in score:
                if x['rho']<1.30:continue
                if pair is None:pair=[pic(oldfile(part,a,i,z)) for z in [0,tag]]
                out[str(x['rank'])]=contour(*pair,obs['cards'][x['rank']-1])
                count+=1
            save(p,out);num+=1
        print('contour',part,a,num,count,round(time.perf_counter()-started,1),flush=True)
if __name__=='__main__':
    for s in sys.argv[1:]:
        part=s.split(':')[0];mode=s.split(':')[1]if ':'in s else 'weak'
        arms=['S03','S07','S08','S12','S01','S02','S04','S05','S06','S09','S10','S11'] if part=='external' else ARMS
        contour_sample(part,arms,mode)
