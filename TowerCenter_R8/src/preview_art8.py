"""Consecutive views of a single pre-selected crop under acquisition-channel controls."""
from base8 import *
from preview8 import convert
import base64
def main():
    group=check(A/'preview.json');i=group['ids'][30]
    q=next(z for z in poses8('repeat8') if z['id']==i)
    a='v';img=pic(path8('repeat8',a,i,0))
    w=304;h=208;u=int(round(q['gt_u']));v=int(round(q['gt_v']))
    l=max(0,min(W-w,u-w//2));t=max(0,min(H-h,v-h//2))
    controls={'source':img,**{name:convert(img,size,group['quality'])for name,size in group['sizes'].items()}}
    out={}
    for key,im in controls.items():
        patch=im[t:t+h,l:l+w]
        ok,raw=cv.imencode('.png',patch,[cv.IMWRITE_PNG_COMPRESSION,4])
        assert ok
        out[key]='data:image/png;base64,'+base64.b64encode(raw.tobytes()).decode('ascii')
    save(ROOT/'report/preview8.json',dict(id=i,arm=a,px=w,py=h,top=t,left=l,images=out))
    print('Same region at all four settings',a,i)
if __name__=='__main__':main()
