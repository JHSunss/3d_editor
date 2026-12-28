"""Check the image-overlap criterion using pure-Python convex clipping.
Uses the ordered reference and proposals projected into the level image.
"""
from pathlib import Path
import math,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from verify import ck,load_jsonl,orient,project
def area(p):
    return sum(a[0]*b[1]-a[1]*b[0]for a,b in zip(p,p[1:]+p[:1]))*.5
def iou(a,b):
    cut=a
    sign=1 if area(b)>0 else -1
    for p,q in zip(b,b[1:]+b[:1]):
        line=lambda r:sign*((q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0]))
        out=[]
        for x,y in zip(cut,cut[1:]+cut[:1]):
            l,t=line(x),line(y)
            if (l>=0)!=(t>=0):
                k=l/(l-t)
                out.append([x[i]+k*(y[i]-x[i])for i in [0,1]])
            if t>=0:out.append(y)
        cut=out
    joint=abs(area(cut))
    return joint/(abs(area(a))+abs(area(b))-joint)
def run():
    count=0;worst=0
    for part in ['cases','nearby','extended','preview']:
        for r in load_jsonl(part):
            if not r['n']:continue
            _,pair=orient(r)
            for x in r['cards']:
                b=x['box'];n=b['n']
                if n!=r['n']:continue
                target,rot,valid,depth=pair[int(b['source']!=0)]
                scale=b['side']/(2*math.sin(math.pi/n))
                theta0=b['theta']-math.pi/2-math.pi/n
                points=[project([b['u']+math.cos(theta0+math.tau*j/n)*scale,b['v']+math.sin(theta0+math.tau*j/n)*scale],rot,True)for j in range(n)]
                m=iou(points,target)
                count+=1;worst=max(worst,abs(m-x['iou']))
                ck((m>=.5)==(x['iou']>=.5),'overlap criterion',r['case'],r['id'],m,x['iou'])
    print('Independent clipping',count,'same-shape trial contours. All half-overlap decisions match. Max absolute numerical difference:',worst)
if __name__=='__main__':run()
