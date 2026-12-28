"""Local offline R8-B candidate preview. No flight control, upload, or coordinate service."""
from pathlib import Path
import argparse,sys,os,math,json,base64,time
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/'src'),str(ROOT.parent/'TowerCenter_R3/.runtime')]
for k in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[k]='1'
os.environ.setdefault('NUMBA_CACHE_DIR',str(ROOT/'cache/jit'))
import cv2 as cv
import numpy as np
cv.setNumThreads(1);cv.ocl.setUseOpenCL(False)
from consensus8 import prepare_full,confirm
from axis8 import parallel,opposite
from twist8 import rotation
from shape7 import shape
from probe8 import picture_check
def load_image(p):
    z=cv.imdecode(np.fromfile(str(p),'u1'),cv.IMREAD_COLOR|cv.IMREAD_IGNORE_ORIENTATION)
    if z is None:raise ValueError('读图失败')
    picture_check(z);return z
def image_url(x,width=1152,quality=88):
    m=cv.resize(x,(width,round(width*9/16)),interpolation=cv.INTER_AREA)
    ok,buf=cv.imencode('.jpg',m,[cv.IMWRITE_JPEG_QUALITY,quality])
    if not ok:raise ValueError('编码失败')
    return 'data:image/jpeg;base64,'+base64.b64encode(buf.tobytes()).decode('ascii')
def ascard(b,q):
    data=dict(**shape(b),source=b['source'],rank=b['rank'],accepted=bool(q['accepted']))
    if data['accepted']:
        data.update(x=q['ex'],y=q['ey'],x2=q['ex']-q['move_x'],y2=q['ey']-q['move_y'],h=q['hat_h'])
    return data
def evaluate(x,y,pp,f,rise,mode='aligned',plumb=None,multi_review=False):
    picture_check(x);picture_check(y)
    if not np.isfinite([*pp,f,rise]).all() or len(pp)!=2 or f<=0 or rise<=0 or not (0<=pp[0]<1920 and 0<=pp[1]<1080):
        raise ValueError('输入需要有效焦距、主点与正的相对高差')
    pp=np.array(pp,float)
    if np.array_equal(x,y):raise ValueError('两张图片完全相同，不能估计尺度')
    if plumb is not None and (mode!='parallel' or len(plumb)!=2 or not np.isfinite(plumb).all()):
        raise ValueError('首帧旋转向量仅可用于 parallel 模式')
    if mode=='aligned':
        views=(x,y);info={'reason':'aligned'};note='输入已对齐，且首帧正俯。'
    elif mode=='parallel':
        datum=rotation([*plumb,0.]) if plumb is not None else None
        views,info=parallel(x,y,pp,f,datum)
        note='图像校正帧间转动。'+('首帧采用外部校准。'if datum is not None else '首帧是否正俯仍需确认。')
    elif mode=='opposite':
        views,info=opposite(x,y,pp,f)
        note='试验性反向观测。依赖近铅垂转轴和相机固定偏差，无法消除地面方向固定的倾斜。'
    else:raise ValueError(mode)
    if views is None:raise ValueError('无法可靠对齐两次观测，本组拒判。原因代码 '+info['reason'])
    options,scale,obs,more=prepare_full(*views,pp,f,rise)
    supplemental=None
    if multi_review:
        from center8 import complete
        from multi8 import multiple
        all_options,s=complete(obs,more,f)
        display,scale,supplemental=multiple(s)
        options=[all_options[z['rank']-1]for z in display]
        note+=' 启用了试验性的多框复核。'+('本组发现尺度冲突。' if supplemental else '本组未触发附加规则。')
    return views,options,dict(mode=mode,note=note,angle=info.get('estimated_deg'),tested=len(obs['cards'])+len(more),consensus=scale,review=supplemental)
def webpage(data,path):
    def tpl(name):return (ROOT/'report'/name).read_text(encoding='utf8')
    packed=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'),default=lambda x:x.tolist()).replace('</','<\\/')
    out=tpl('trial.tpl').replace('@@STYLE@@',tpl('common.css')+'\n'+tpl('trial.css')).replace('@@CODE@@',tpl('trial.js')).replace('@@DATA@@',packed)
    if '@@' in out:raise ValueError('未完成的页面模板')
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(out,encoding='utf-8',newline='\n')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--first',type=Path,required=True)
    p.add_argument('--upper',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    for name in ['rise','cx','cy','focal']:p.add_argument('--'+name,required=True,type=float)
    p.add_argument('--mode',choices=['aligned','parallel','opposite'],default='aligned')
    p.add_argument('--plumb',nargs=2,type=float,help='Calibrated first-frame camera rotvec x/y components (degrees); not flight Euler angles.')
    p.add_argument('--multi-review',action='store_true',help='Optional, separately evaluated scale review. Default off.')
    s=p.parse_args()
    if s.out.exists() or s.out.suffix.lower()!='.html':p.error('请提供尚未被占用的 .html 文件名')
    t=time.perf_counter()
    try:ims,choices,extra=evaluate(load_image(s.first),load_image(s.upper),[s.cx,s.cy],s.focal,s.rise,s.mode,s.plumb,s.multi_review)
    except (ValueError,OSError,cv.error) as exc:p.error(str(exc))
    menu=[ascard(c['box'],c['result'])for c in choices]
    item=dict(images=[image_url(z,1440,92)for z in ims],rise=s.rise,menus=dict(r8b=menu),id='own',arm='local')
    webpage(dict(local=True,cases=[item],extra=extra),s.out)
    print('本地试算完成',s.out,len(menu),'个可选项。用时 %.2f 秒。'%(time.perf_counter()-t))
    print('图片包含在文件内。没有参考真值，输出仅供离线复核。')
if __name__=='__main__':main()
