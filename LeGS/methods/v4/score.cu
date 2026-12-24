// Read-only local compositing of one counterfactual at a time.
// Full-frame native tile coverage, sorted by camera-space z. One block per changed tile.
#include <cuda_runtime.h>
#include <cmath>
#include <cstdint>
struct View {
 const float* z;
 const float2* xy;
 const float4* co;
 const float* rgb;
 int n;
};
struct Pix { float r,g,b,t; };
__device__ inline float add_one(const View& v,int idx,int x,int y,Pix& p,bool& done){
 if(done)return 0.f;
 float2 xy=v.xy[idx];
 float4 c=v.co[idx];
 float dx=xy.x-x,dy=xy.y-y;
 float power=-0.5f*(c.x*dx*dx+c.z*dy*dy)-c.y*dx*dy;
 if(power>0||c.w<0)return 0.f;
 float alpha=fminf(.99f,c.w*expf(power));
 if(alpha<1.f/255.f)return 0.f;
 float tt=p.t*(1-alpha);
 if(tt<.0001f){done=true;return 0.f;}
 float a=alpha*p.t;
 p.r+=v.rgb[3*idx]*alpha*p.t;
 p.g+=v.rgb[3*idx+1]*alpha*p.t;
 p.b+=v.rgb[3*idx+2]*alpha*p.t;
 p.t=tt;
 return a;
}
__device__ inline float clamp(float x){return fminf(1.f,fmaxf(0.f,x));}
__global__ void evaltiles(int N, const int* tasks, const uint2* ranges, const unsigned* ids,
  int nids,int w,int h,View v,View prop,const float* base,const unsigned char* gt,float* out,int* error){
 int j=blockIdx.x;
 if(j>=N)return;
 const int *job=tasks+5*j;
 int tile=job[1],old=job[2],left=job[3],right=job[4];
 int ncol=(w+15)/16;
 if (tile<0||tile>=ncol*((h+15)/16)||left>=prop.n||right>=prop.n||old>=v.n){*error=1;return;}
 int x=(tile%ncol)*16+threadIdx.x%16,y=(tile/ncol)*16+threadIdx.x/16;
 // Keep all 32 lanes alive for the shuffle, even in a partial edge tile.
 const bool inside = x < w && y < h;
 uint2 range=ranges[tile];
 if(range.x>range.y||range.y>nids){*error=2;return;}
 Pix before={0,0,0,1},after={0,0,0,1};
 bool db=!inside,da=!inside;
 float vo=0,vn=0;
 for(int i=range.x;i<range.y&&(!db||!da);++i){
   int ix=ids[i]; if(ix<0||ix>=v.n){*error=3;return;}
   while(left>=0 && prop.z[left]<v.z[ix]){
      vn+=add_one(prop,left,x,y,after,da);left=right;right=-1;
   }
   float a=add_one(v,ix,x,y,before,db);
   if(ix==old){vo+=a;}else{add_one(v,ix,x,y,after,da);}
 }
 while(inside && left>=0){vn+=add_one(prop,left,x,y,after,da);left=right;right=-1;}
 const int k=y*w+x;
 float b[3]={before.r,before.g,before.b};
 float a[3]={after.r,after.g,after.b};
 float gain=0,energy=0,delta=0,before_err=0,check=0;
 if(inside) for(int ch=0;ch<3;++ch){
  float r=gt[k*3+ch]/255.f;
  float c0=clamp(b[ch]),c1=clamp(a[ch]);
  float u=fabsf(c0-r),s=fabsf(c1-r);
  gain+=u-s;energy+=u*u-s*s;delta+=fabsf(c1-c0);
  before_err+=u;check=fmaxf(check,fabsf(b[ch]-base[ch*w*h+k]));
 }
 float z[8]={gain/3,energy/3,delta/3,vo,vn,delta>1.e-6f?1.f:0.f,(delta>1.e-6f?before_err/3:0.f),check};
 for(int d=0;d<8;d++){
  float q=z[d];
  for(int shift=16;shift>0;shift/=2){
   float val=__shfl_down_sync(0xffffffff,q,shift);
   q=d==7?fmaxf(q,val):q+val;
  }
  if((threadIdx.x&31)==0){
    if(d==7)atomicMax((int*)(out+8*j+d),__float_as_int(q));
    else atomicAdd(out+8*j+d,q);
  }
 }
}
extern "C" int trial(int ntasks,const int* tasks,const uint2* ranges,const unsigned* ids,int nids,
int w,int h,int N,const float* z,const float2* xy,const float4* co,const float* rgb,int K,
const float* zz,const float2* yx,const float4* ac,const float* crgb,const float* base,
const unsigned char* gt,float* out,int* error,cudaStream_t stream){
 View v={z,xy,co,rgb,N},p={zz,yx,ac,crgb,K};
 evaltiles<<<ntasks,256,0,stream>>>(ntasks,tasks,ranges,ids,nids,w,h,v,p,base,gt,out,error);
 return int(cudaGetLastError());
}
