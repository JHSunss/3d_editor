/* TowerOrbit R5 | metre geometry; right-handed, local +Z up. Shared by Node and the offline viewer. */
(function(G){
"use strict";
const api=G.Tower=G.Tower||{};
const PI=Math.PI, TAU=2*PI, DEG=PI/180, E=[1,0,0], N=[0,1,0], Z=[0,0,1], O=[0,0,0], I=[E,N,Z];
const add=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]],sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],
 mul=(a,t)=>[a[0]*t,a[1]*t,a[2]*t],mad=(a,b,t)=>[a[0]+t*b[0],a[1]+t*b[1],a[2]+t*b[2]],
 dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],len=a=>Math.hypot(...a),dist=(a,b)=>len(sub(a,b)),
 cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],
 unit=a=>{const s=len(a);if(s<1e-10)throw Error("退化方向");return mul(a,1/s)},
 rot=a=>[Math.cos(a),Math.sin(a),0],at=(d,z,r=0)=>[r*d[0],r*d[1],z],
 up=(p,h)=>[p[0],p[1],p[2]+h],mid=(a,b)=>mul(add(a,b),.5),lerp=(a,b,t)=>mad(a,sub(b,a),t),
 clamp=(v,l,h)=>Math.max(l,Math.min(v,h)),round=(v,n=4)=>Number(v.toFixed(n)),
 rotateBasis=e=>[e,cross(Z,e),Z],index=(i,n=2)=>String(i).padStart(n,"0");
function random(seed){
 let x=seed>>>0;
 return function(){x=(x+0x6d2b79f5)>>>0;let y=x;y=Math.imul(y^y>>>15,1|y);y^=y+Math.imul(y^y>>>7,61|y);return ((y^y>>>14)>>>0)/4294967296};
}
function axes(d,hint=Z){
 const z=unit(d);
 if(Math.abs(dot(z,hint))>.985) hint=Math.abs(z[0])<.87?E:N;
 const y=unit(cross(z,hint));return [cross(y,z),y,z];
}
const box=(c,d,ax=I)=>({kind:"box",c,d,ax});
const rod=(a,b,r,sides=10,r2=r)=>({kind:"round",a,b,r,r2,sides});
const bar=(a,b,w,h=w,hint=Z)=>box(mid(a,b),[w,h,dist(a,b)],axes(sub(b,a),hint));
const angle=(a,b,w,t,hint=Z)=>({kind:"angle",a,b,w,t,ax:axes(sub(b,a),hint)});
function path(pts,r,sides=7){return {kind:"path",pts,r,sides}}
function roundedPath(points,r=.065,k=3){
 const a=[points[0]];
 for(let j=1;j<points.length-1;j++){
  const p=points[j],q=points[j-1],s=points[j+1],step=Math.min(r,.38*dist(p,q),.38*dist(p,s));
  const b=lerp(p,q,step/dist(q,p)),e=lerp(p,s,step/dist(s,p));
  for(let m=0;m<=k;m++){const t=m/k;a.push(lerp(lerp(b,p,t),lerp(p,e,t),t))}
 }
 a.push(points[points.length-1]);return a;
}
function coord(c,m,x,y,z){return mad(mad(mad(c,m[0],x),m[1],y),m[2],z)}
function local(a,m){return [dot(a,m[0]),dot(a,m[1]),dot(a,m[2])]}
function AABB(){return [Infinity,Infinity,Infinity,-Infinity,-Infinity,-Infinity]}
function expand(bb,p){for(let j=0;j<3;j++){bb[j]=Math.min(bb[j],p[j]);bb[j+3]=Math.max(bb[j+3],p[j])}}
function aabbIntersects(a,b,t=0){for(let j=0;j<3;j++)if(a[j+3]<b[j]-t||b[j+3]<a[j]-t)return false;return true}
function radius(s,k){return .5*(s.d[0]*Math.abs(dot(k,s.ax[0]))+s.d[1]*Math.abs(dot(k,s.ax[1]))+s.d[2]*Math.abs(dot(k,s.ax[2])))}
function sat(a,b){
 const t=sub(b.c,a.c);let low=Infinity;
 function sep(k){const d=radius(a,k)+radius(b,k)-Math.abs(dot(t,k));low=Math.min(low,d);return d<=0}
 for(let i=0;i<3;i++){if(sep(a.ax[i])||sep(b.ax[i]))return low}
 for(let i=0;i<3;i++)for(let j=0;j<3;j++){
  const k=cross(a.ax[i],b.ax[j]);if(len(k)>1e-8&&sep(unit(k)))return low
 }
 return low;
}
function pointGap(s,p){
 if(s.kind==="box"){
  const q=local(sub(p,s.c),s.ax);
  return Math.hypot(...q.map((v,i)=>Math.max(0,Math.abs(v)-s.d[i]/2)));
 }
 if(s.kind==="angle"){
  const [x,y,z]=local(sub(p,s.a),s.ax),t=s.t/2,w=s.w-t;
  const away=(p,n)=>Math.max(0,-t-p,p-n);
  return Math.hypot(Math.max(-z,z-dist(s.a,s.b),0),Math.min(Math.hypot(away(x,w),away(y,t)),Math.hypot(away(y,w),away(x,t))));
 }
 if(s.kind==="path"){
  let gap=Infinity;
  for(let j=1;j<s.pts.length;j++){
    const a=s.pts[j-1],e=sub(s.pts[j],a),h=clamp(dot(e,sub(p,a))/dot(e,e),0,1);
    gap=Math.min(gap,dist(p,mad(a,e,h))-s.r);
  }
  return Math.max(0,gap)
 }
 const d=sub(s.b,s.a),length=len(d),t=dot(sub(p,s.a),d)/(length*length);
 const radial=dist(p,mad(s.a,d,t))-(s.r+(s.r2-s.r)*clamp(t,0,1));
 return Math.hypot(Math.max(0,-t,t-1)*length,Math.max(0,radial));
}
function shapeCenter(s){return s.kind==="box"?s.c:s.kind==="path"?s.pts[Math.floor(s.pts.length/2)]:mid(s.a,s.b)}
function boxProxy(s){
 if(s.kind==="box")return s;
 const d=dist(s.a,s.b),c=mid(s.a,s.b);
 if(s.kind==="angle")return box(mad(mad(c,s.ax[0],(s.w-s.t)/2),s.ax[1],(s.w-s.t)/2),[s.w,s.w,d],s.ax);
 const r=2*Math.max(s.r,s.r2);
 return box(c,[r,r,d],axes(sub(s.b,s.a)));
}
function mesh(scene){
 const vertices=[],faces=[],owners=[],offsets=[],voffsets=[];
 const addV=v=>{vertices.push(...v);expand(bounds,v);return vertices.length/3-1};
 let bounds,owner;
 function tri(i,j,k){faces.push(i,j,k);owners.push(owner)}
 function shell(start,n,count){
   for(let j=1;j<count;j++){
    const a=start+n*(j-1),b=a+n;
    for(let i=0;i<n;i++){const u=(i+1)%n;tri(a+i,a+u,b+u);tri(a+i,b+u,b+i)}
   }
   const end=start+n*(count-1);
   for(let i=1;i<n-1;i++){tri(start,start+i+1,start+i);tri(end,end+i,end+i+1)}
 }
 for(owner=0;owner<scene.parts.length;owner++){
  let part=scene.parts[owner];bounds=AABB();voffsets.push(vertices.length/3);offsets.push(faces.length/3);
  for(const s of part.shapes){
   const start=vertices.length/3;
   if(s.kind==="box"){
     let [x,y,z]=mul(s.d,.5);
     for(const h of [-z,z])for(const [a,b] of [[-x,-y],[x,-y],[x,y],[-x,y]])addV(coord(s.c,s.ax,a,b,h));
     shell(start,4,2);
   }else if(s.kind==="angle"){
     let t=s.t/2,w=s.w-t;
     for(const c of [s.a,s.b])for(const [x,y] of [[-t,-t],[w,-t],[w,t],[t,t],[t,w],[-t,w]])addV(coord(c,s.ax,x,y,0));
     shell(start,6,2);
   }else{
    const points=s.kind==="path"?s.pts:[s.a,s.b]; let u;
    for(let j=0;j<points.length;j++){
      const c=points[j],p=j?unit(sub(c,points[j-1])):O,q=j<points.length-1?unit(sub(points[j+1],c)):O;
      const d=unit(add(p,q));
      let m=axes(d,u||Z); u=m[0];
      const rr=s.kind==="round"&&j?s.r2:s.r;
      for(let k=0;k<s.sides;k++){
        const a=TAU*k/s.sides;addV(mad(mad(c,m[0],rr*Math.cos(a)),m[1],rr*Math.sin(a)));
      }
    }
    shell(start,s.sides,points.length);
   }
  }
  part.bounds=bounds;
  part.position=mid(bounds.slice(0,3),bounds.slice(3));
  part.dimensions=sub(bounds.slice(3),bounds.slice(0,3));
 }
 offsets.push(faces.length/3);voffsets.push(vertices.length/3);
 return {V:new Float64Array(vertices),F:new Uint32Array(faces),owner:new Uint32Array(owners),fo:new Uint32Array(offsets),vo:new Uint32Array(voffsets)}
}
const zones=["ground","cabinet","shaft","device","support","cable","crown"];
const labels=["站坪与基础","机柜与雨棚","塔身与节点","设备外壳","支架与抱杆","线缆","塔顶附件"];
const palette=["#879da3","#efad5a","#acbac6","#54d7c2","#75a8fa","#f27777","#d1a5ff"];
Object.assign(api,{PI,TAU,DEG,E,N,Z,O,I,add,sub,mul,mad,dot,len,dist,cross,unit,rot,at,up,mid,lerp,clamp,round,rotateBasis,index,random,axes,box,rod,bar,angle,path,roundedPath,coord,local,AABB,expand,aabbIntersects,radius,sat,pointGap,shapeCenter,boxProxy,mesh,zones,labels,palette});
})(globalThis);
