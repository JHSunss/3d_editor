/* Independent browser implementation of the R4 exterior, same-side three-centre and graph tests.
   No server, no raster approximation, and no camera-to-plan feedback. */
(function(G){
"use strict";
const A=G.Tower,{sensor}=A;
function makeBVH(m){
 const v=m.V,f=m.F,n=f.length/3,order=new Uint32Array(n),data=new Float64Array(n*9);
 const centers=[new Float64Array(n),new Float64Array(n),new Float64Array(n)];
 for(let i=0;i<n;i++){
   order[i]=i;
   for(let j=0;j<3;j++){
    const a=v[f[i*3]*3+j],b=v[f[i*3+1]*3+j],c=v[f[i*3+2]*3+j];
    data[i*9+j]=a;data[i*9+3+j]=b-a;data[i*9+6+j]=c-a;centers[j][i]=(a+b+c)/3
   }
 }
 const max=2*n,box=new Float64Array(max*6),left=new Int32Array(max),end=new Uint32Array(max),skip=new Uint32Array(max);
 let size=0;
 function median(b,e,k,values){
    let l=b,r=e-1;
    while(l<r){
      let i=l,j=r,cut=values[order[(l+r)>>1]];
      while(i<=j){
        while(values[order[i]]<cut)i++;
        while(values[order[j]]>cut)j--;
        if(i<=j){const t=order[i];order[i++]=order[j];order[j--]=t}
      }
      if(k<=j)r=j;else if(k>=i)l=i;else break;
    }
 }
 function node(b,e){
    const id=size++,a=6*id;
    let axis=0,spread=-1;
    for(let k=0;k<3;k++){
      let lo=Infinity,hi=-Infinity,cmin=Infinity,cmax=-Infinity;
      for(let j=b;j<e;j++){
        const i=order[j],p=i*9+k,x=data[p],y=x+data[p+3],z=x+data[p+6],c=centers[k][i];
        lo=Math.min(lo,x,y,z);hi=Math.max(hi,x,y,z);cmin=Math.min(cmin,c);cmax=Math.max(cmax,c)
      }
      box[a+k]=lo-1e-8;box[a+k+3]=hi+1e-8;
      if(cmax-cmin>spread){spread=cmax-cmin;axis=k}
    }
    if(e-b>9){
       const cut=(b+e)>>1;median(b,e,cut,centers[axis]);left[id]=-1;
       node(b,cut);node(cut,e);
    }else{left[id]=b;end[id]=e}
    skip[id]=size;
 }
 node(0,n);
 function clear(x,y,z,dx,dy,dz,ignore){
    const rx=Math.abs(dx)>1e-14?1/dx:1e15,ry=Math.abs(dy)>1e-14?1/dy:1e15,rz=Math.abs(dz)>1e-14?1/dz:1e15;
    const eps=1e-5/Math.sqrt(dx*dx+dy*dy+dz*dz);
    let id=0;
    while(id<size){
       const a=6*id,x1=(box[a]-x)*rx,x2=(box[a+3]-x)*rx,y1=(box[a+1]-y)*ry,y2=(box[a+4]-y)*ry,z1=(box[a+2]-z)*rz,z2=(box[a+5]-z)*rz;
       if(Math.max(eps,Math.min(x1,x2),Math.min(y1,y2),Math.min(z1,z2))>Math.min(1,Math.max(x1,x2),Math.max(y1,y2),Math.max(z1,z2))){
          id=skip[id];continue;
       }
       if(left[id]>=0)for(let j=left[id];j<end[id];j++){
         const fi=order[j];if(fi===ignore)continue;
         const o=9*fi,ax=data[o],ay=data[o+1],az=data[o+2],ex=data[o+3],ey=data[o+4],ez=data[o+5],wx=data[o+6],wy=data[o+7],wz=data[o+8];
         const hx=dy*wz-dz*wy,hy=dz*wx-dx*wz,hz=dx*wy-dy*wx,det=ex*hx+ey*hy+ez*hz;
         if(Math.abs(det)<1e-14)continue;
         const sx=x-ax,sy=y-ay,sz=z-az,b=1/det,u=(sx*hx+sy*hy+sz*hz)*b;
         if(u<0||u>1)continue;
         const qx=sy*ez-sz*ey,qy=sz*ex-sx*ez,qz=sx*ey-sy*ex,alpha=(dx*qx+dy*qy+dz*qz)*b;
         if(alpha<0||u+alpha>1)continue;
         const t=(wx*qx+wy*qy+wz*qz)*b;
         if(t>eps&&t<1)return false;
       }
       id++;
    }
    return true;
 }
 return {clear,size};
}
function project(x,y,z,M,i){
 const d=x*M[i+6]+y*M[i+7]+z*M[i+8];
 if(d<.1)return false;
 const a=(x*M[i]+y*M[i+1]+z*M[i+2])/d,b=(x*M[i+3]+y*M[i+4]+z*M[i+5])/d;
 const r=a*a+b*b;if(r>1.10)return false;
 const k=sensor.k,l=1+r*(k[0]+r*(k[1]+k[4]*r));
 const u=sensor.f*(a*l+2*k[2]*a*b+k[3]*(r+2*a*a))+sensor.cx;
 const v=sensor.f*(b*l+k[2]*(r+2*b*b)+2*k[3]*a*b)+sensor.cy;
 return 105.6<=u&&u<5174.4&&79.12<=v&&v<3876.88;
}
function domain(s,draw,bvh,n=512){
 if(![512,2048].includes(n))throw Error("探针数须为 512 或 2048");
 const C=new Float64Array(3*n),P=draw.P,N=draw.N;
 C.set(A.targets(s));
 if(n>512){
   if(!A.extraProbes||A.extraProbes.length!==3*(n-512))throw Error("缺少加密外部探针");
   for(let k=0;k<A.extraProbes.length;k+=3){
      const a=A.TAU*A.extraProbes[k],r=6+16*A.extraProbes[k+1],i=3*512+k;
      C[i]=Math.cos(a)*r;C[i+1]=Math.sin(a)*r;C[i+2]=.5+(s.top+9.5)*A.extraProbes[k+2]
   }
 }
 const outer=new Uint8Array(draw.zone.length);
 for(let j=0;j<outer.length;j++){
  const p=j*3,x=P[p],y=P[p+1],z=P[p+2];
  for(let k=0;k<C.length;k+=3){
    const a=C[k]-x,b=C[k+1]-y,c=C[k+2]-z,cos=a*N[p]+b*N[p+1]+c*N[p+2];
    if(cos*cos<.04*(a*a+b*b+c*c))continue;
    if(bvh.clear(x,y,z,a,b,c,draw.face[j])){outer[j]=1;break}
  }
 }
 return outer;
}
function usable(v,num,start,mm){
 if(num<3)return 0;
 let has=0,maxd=mm*.001*sensor.f*.5,error=(.0009999999999999999*mm*sensor.f/.75)**2;
 let close=0;
 for(let a=0;a<num;a++)if(v[start+4*a+3]<=maxd)close++;
 for(let a=0;a<num-1;a++){
  const x=start+4*a,d=v[x+3];
  if(has&&d>maxd)continue;
  for(let b=a+1;b<num;b++){
   const y=start+4*b,t=v[x]*v[y]+v[x+1]*v[y+1]+v[x+2]*v[y+2];
   if(t<.5-1e-12||t>.984807753012208+1e-12)continue;
   has=1;
   if(close<3)return 1;
   const e=v[y+3];
   if(Math.max(d,e)<=maxd&&d*d+e*e<=error*(1-t*t))return 2;
  }
 }
 return has;
}
function connected(frame,shared,obs,limit,points){
 const n=obs.length,reach=new Uint8Array(n),queue=[0];reach[0]=1;
 let edges=0,isolated=0;
 for(let i=0;i<n;i++){
  let degree=0;
  for(let j=0;j<n;j++){
    if(i===j||frame[i].stop===frame[j].stop)continue;
    const h=shared[Math.min(i,j)*n+Math.max(i,j)];
    if(h>=points&&h>=limit*Math.min(obs[i],obs[j]))degree++;
  }
  edges+=degree;if(!degree)isolated++;
 }
 let groups=0,largest=0;
 for(let root=0;root<n;root++){
  if(root&&reach[root])continue;
  groups++;queue.length=0;queue.push(root);reach[root]=1;
  for(let a=0;a<queue.length;a++){
    const i=queue[a];
    for(let j=0;j<n;j++){
      if(reach[j]||frame[i].stop===frame[j].stop)continue;
      const h=shared[Math.min(i,j)*n+Math.max(i,j)];
      if(h>=points&&h>=limit*Math.min(obs[i],obs[j])){reach[j]=1;queue.push(j)}
    }
  }
  largest=Math.max(largest,queue.length)
 }
 return {groups,edges:edges/2,isolated,largest,photos:n};
}
function evaluate(s,bvh,draw,outer,route,pose,progress){
 const positions=A.stations(route,pose),{stops,frames,C,M}=positions;
 const P=draw.P,N=draw.N,zones=draw.zone,n=stops.length,nf=frames.length;
 const result=new Uint8Array(outer.length),v=new Float64Array(8*n),ids=new Int32Array(nf);
 const frameCounts=new Uint32Array(nf),shared=new Uint32Array(nf*nf),exposure=new Uint8Array(outer.length*nf);
 const groups=Array.from({length:7},()=>({outer:0,G:0,D:0,one:0,three:0})),bands=Array.from({length:8},()=>({n:0,g:0,d:0}));
 const part=s.parts.map(()=>({n:0,g:0,d:0}));
 for(let i=0;i<outer.length;i++){
    if(progress&&i%256===0)progress(i/outer.length);
    if(!outer[i])continue;
    const k=3*i,x=P[k],y=P[k+1],z=P[k+2],zone=zones[i],w=sensor.mm[zone];
    let nr=0,nl=0,nobs=0;
    for(let j=0;j<n;j++){
       const t=3*j,dx=x-C[t],dy=y-C[t+1],dz=z-C[t+2],d=Math.sqrt(dx*dx+dy*dy+dz*dz);
       const cos=(dx*N[k]+dy*N[k+1]+dz*N[k+2])/d;if(Math.abs(cos)<.25)continue;
       const shots=stops[j].photos,k1=shots[0],k2=shots[1];
       const yes=project(dx,dy,dz,M,9*k1),more=k2!==undefined&&project(dx,dy,dz,M,9*k2);
       if(!(yes||more)||!bvh.clear(x,y,z,-dx,-dy,-dz,draw.face[i]))continue;
       if(yes){exposure[i*nf+k1]=1;frameCounts[k1]++;ids[nobs++]=k1}
       if(more){exposure[i*nf+k2]=1;frameCounts[k2]++;ids[nobs++]=k2}
       const pos=4*(cos<0?n+nl++:nr++);
       v[pos]=dx/d;v[pos+1]=dy/d;v[pos+2]=dz/d;v[pos+3]=d;
    }
    if(!draw.extentOnly)for(let a=0;a<nobs;a++)for(let b=a+1;b<nobs;b++)shared[ids[a]*nf+ids[b]]++;
    const score=Math.max(usable(v,nr,0,w),usable(v,nl,n*4,w));
    result[i]=score===2?4:score===1?3:nobs?2:1;
    const group=groups[zone];group.outer++;group.G+=Number(score>0);group.D+=Number(score===2);group.one+=Number(nobs>0);group.three+=Number(Math.max(nl,nr)>=3);
    const count=part[draw.object[i]];count.n++;count.g+=Number(score>0);count.d+=Number(score===2);
    if(zone===2){
       const bin=bands[A.clamp(Math.floor(z/s.steel*8),0,7)];bin.n++;bin.g+=Number(score>0);bin.d+=Number(score===2)
    }
 }
 for(const g of groups){
   g.Gpct=100*g.G/Math.max(1,g.outer);g.Dpct=100*g.D/Math.max(1,g.outer);
   g.pass=g.outer>0&&g.Gpct>=80&&g.Dpct>=60;
   g.loss=(Math.max(0,80-g.Gpct)+Math.max(0,60-g.Dpct))/2;
 }
 const graph=connected(frames,shared,frameCounts,.02,8),strictGraph=connected(frames,shared,frameCounts,.10,12);
 const ready=route.order&&graph.groups===1;
 const all=ready&&groups.every(g=>g.pass),complete=all&&bands.every(b=>b.d>0);
 return {result,groups,bands,graph,strictGraph,exposure,frameCounts,part,route,energy:A.cost(route),
          all,complete,base:ready&&groups[0].pass&&groups[1].pass,strict:all&&bands.every(b=>b.n>=8&&b.d>=.6*b.n),
          G:groups.reduce((x,g)=>x+g.Gpct,0)/7,D:groups.reduce((x,g)=>x+g.Dpct,0)/7,loss:groups.reduce((x,g)=>x+g.loss,0)/7};
}
Object.assign(A,{makeBVH,project,domain,usable,evaluate});
})(globalThis);
