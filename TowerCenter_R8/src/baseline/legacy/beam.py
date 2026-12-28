"""Look for a continuous metal member through each predicted edge strip."""
import numpy as np
import math
from numba import njit

@njit(cache=True,inline='always')
def sample(im,x,y):
    i=int(x);j=int(y)
    l=x-i;m=y-j
    if i<0 or j<0 or i+1>=im.shape[1] or j+1>=im.shape[0]:return -800.,0.,0.
    b=(1.-m)*((1.-l)*im[j,i,0]+l*im[j,i+1,0])+m*((1.-l)*im[j+1,i,0]+l*im[j+1,i+1,0])
    g=(1.-m)*((1.-l)*im[j,i,1]+l*im[j,i+1,1])+m*((1.-l)*im[j+1,i,1]+l*im[j+1,i+1,1])
    r=(1.-m)*((1.-l)*im[j,i,2]+l*im[j,i+1,2])+m*((1.-l)*im[j+1,i,2]+l*im[j+1,i+1,2])
    return .25*b+.55*g+.2*r,.85*(r-b),.5*(g-.5*(r+b))
@njit(cache=True,nogil=True)
def beam_features(im,hyp):
    out=np.zeros((len(hyp),24),np.float32)
    samples=25
    buf=np.empty((130,samples,3),np.float32)
    ms=np.empty((130,3),np.float32)
    for i in range(len(hyp)):
        p=hyp[i]
        if p[5]<16:continue
        n=int(p[6]);cx=p[1];cy=p[2];ex=p[3];ey=p[4];s=p[5]
        ca=-.5 if n==3 else 0.;sa=.8660254037844386 if n==3 else 1.
        ap=s*(.288675134594813 if n==3 else .5)
        # Search a short strip about the projected edge, exploiting lengthwise homogeneity
        # and a contrasting neighbourhood on BOTH sides. No target color is assumed.
        half=min(36,int(2+s*.075))
        band=max(3,min(19,int(.037*s+.5)))
        mid=half+band+1
        contact=np.zeros((4,11),np.float64)
        adjx=0.;adjy=0.;adjr=0.;sumq=0.;coherence=0.;diffr=0.
        for j in range(n):
            mx=cx+ey*ap;my=cy-ex*ap
            good=0;chg=0.;uniform=0.
            base=0.
            for t in range(2*mid+1):
                sy=t-mid;accy=0.;accr=0.;accg=0.
                for k in range(samples):
                    sx=s*(k-12)*.033
                    u,w,v=sample(im,mx+ey*sy+sx*ex,my-ex*sy+sx*ey)
                    buf[t,k,0]=u;buf[t,k,1]=w;buf[t,k,2]=v
                    accy+=u;accr+=w;accg+=v
                ms[t,0]=accy/samples;ms[t,1]=accr/samples;ms[t,2]=accg/samples
            best=-100.;tbest=0
            for t in range(mid-half,mid+half+1):
                if ms[t,0]<0:continue
                sim=0.;d1=0.;d2=0.;dk=0.;delta=0.;dev=0.;dmin=0.;ds=0.;dy=0.;col=0.;dsym=0.
                for k in range(samples):
                    y=buf[t,k,0];r=buf[t,k,1];g=buf[t,k,2]
                    if y<0:continue
                    # bounded robust distances, in luminance + opponent axes
                    diff=abs(y-ms[t,0])+abs(r-ms[t,1])+abs(g-ms[t,2])
                    hom=11./(11.+diff)
                    sim+=hom
                    a=abs(y-buf[t-band,k,0])+abs(r-buf[t-band,k,1])+abs(g-buf[t-band,k,2])
                    b=abs(y-buf[t+band,k,0])+abs(r-buf[t+band,k,1])+abs(g-buf[t+band,k,2])
                    u=a/(a+20.);v=b/(b+20.)
                    d1+=u;d2+=v;dmin+=min(u,v);dk+=min(u,v)*hom
                    if k>0:
                        ds+=min(1.,(abs(y-buf[t,k-1,0])+abs(r-buf[t,k-1,1]))/18.)
                    dev+=min(60.,diff)
                sim/=samples;d1/=samples;d2/=samples
                md=min(d1,d2)
                sym=.5*md+.5*dmin/samples
                sharp=1.-ds/(samples-1)
                a=.34*sim+.22*sharp+.44*sym
                q=(t-mid)/half
                val=a-.12*abs(q)
                base+=a
                if val>best:
                    tbest=t-mid
                    best=val
                    contact[j,0]=sim;contact[j,1]=sym;contact[j,2]=sharp;contact[j,3]=dk/samples
                    contact[j,4]=ms[t,0];contact[j,5]=ms[t,1];contact[j,6]=ms[t,2]
                    contact[j,7]=val;contact[j,8]=a;contact[j,9]=md
            if best>0:
                contact[j,10]=contact[j,8]-base/(2*half+1)
                adjx+=ey*tbest;adjy-=ex*tbest;adjr+=tbest;sumq+=abs(tbest)
            ex,ey=ca*ex-sa*ey,sa*ex+ca*ey
        for k in range(11):
            out[i,k]=np.mean(contact[:n,k])
        out[i,11]=min(contact[:n,7]);out[i,12]=min(contact[:n,3])
        out[i,13]=np.std(contact[:n,4]);out[i,14]=np.std(contact[:n,5]);out[i,15]=np.std(contact[:n,6])
        out[i,16]=adjx*2./n;out[i,17]=adjy*2./n;out[i,18]=adjr/n;out[i,19]=sumq/(half*n)
        # Consistency across all fitted sides. A triangle/square cut through different objects scores poorly.
        out[i,20]=np.std(contact[:n,7])
        out[i,21]=np.min(contact[:n,0]);out[i,22]=np.min(contact[:n,1]);out[i,23]=np.min(contact[:n,2])
    return out
BFIELDS='hom sym flat jointly light warm green beam peakBeam ridge peakDelta minBeam minJoint sdL sdR sdG deltaX deltaY deltaR devOffset sdBeam minHom minSym minFlat'.split()
