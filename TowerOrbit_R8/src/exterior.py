"""Route-independent inspection envelope. Visibility is checked against the entire triangle soup."""
from core import *
PROBES=512
DENSE_PROBES=2048
from scipy.stats import qmc

def cameras(top,n=PROBES,seed=61937):
    seq=qmc.Sobol(d=3,scramble=True,seed=seed).random_base2(int(np.ceil(np.log2(n))))[:n]
    a=2*np.pi*seq[:,0]
    r=6.+16.*seq[:,1]
    z=.5+(top+9.5)*seq[:,2]
    return np.ascontiguousarray(np.column_stack([r*np.cos(a),r*np.sin(a),z]))

@njit(parallel=True,cache=True)
def first_ray(V,F,h,order,box,P,N,idx,C):
    # zero = no demonstrated line of sight, positive = one-based probe index
    output=np.zeros(len(P),np.int32)
    for i in prange(len(P)):
        for k in range(len(C)):
            x,y,z=C[k,0]-P[i,0],C[k,1]-P[i,1],C[k,2]-P[i,2]
            s=x*N[i,0]+y*N[i,1]+z*N[i,2]
            if s*s < .04*(x*x+y*y+z*z):
                continue
            if clear_segment(V,F,h,order,box,P[i],C[k],idx[i]):
                output[i]=k+1
                break
    return output

def domain(triangles,draw,n=PROBES,seed=61937):
    top=triangles[0][:,2].max()
    return first_ray(*triangles,*draw[:3],cameras(top,n,seed))

def exposed(first,k=PROBES):
    return (first>0)&(first<=k)

def pack(arr,path):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_suffix(".staging.npz")
    np.savez_compressed(tmp,**arr)
    tmp.replace(path)

