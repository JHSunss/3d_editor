"""Stand-alone offline experiment dashboard, backed by the actual tables."""
from brief8 import *
from urllib.parse import quote
def build():
    from book8 import BASENAME
    folder=ROOT/'report';read=lambda k:(folder/k).read_text(encoding='utf8')
    d={}
    for name in ['summary','pair','paired_intervals','length_ablation','clicks','shared_replay','nearby_summary','altitude','turn_angles','extended_summary','timing_summary','preview_summary']:
        values=readtab(D/(name+'.csv'))
        if name in ('summary','pair'):values=[q for q in values if not q['group'].startswith('V8-')]
        d[name]=values
    d['examples']=json.loads(read('exhibits.json'))
    d['preview']=json.loads(read('preview8.json'))
    d['scale']=[{k:q[k] for k in ('case','dz','ex','ey','truth_x','truth_y')}for q in readtab(D/'trials.csv')
        if q['case']in ('main','z5')and q['policy']=='r8b'and q['accepted']]
    path='output/pdf/'+quote(BASENAME)
    html=read('lab.tpl').replace('@@CSS@@',read('common.css')+'\n'+read('lab.css'))
    html=html.replace('@@JS@@',read('dashboard.js')+'\n'+read('cases.js'))
    html=html.replace('@@PDF@@',path+'.pdf').replace('@@WEB@@',path+'.html')
    h=html.replace('@@JSON@@',json.dumps(d,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('</','<\\/'))
    if '@@' in h:raise ValueError('Unfinished template')
    target=ROOT/'index.html';target.write_text(h,encoding='utf8',newline='\n')
    print('Offline report',len(d['examples']),len(d['scale']),target.stat().st_size)
if __name__=='__main__':build()
