/* This file is deliberately scene-free. No object list, terrain model, layer IDs, count or azimuth API. */
(function(G){
"use strict";
const A=G.Tower,{clamp,round,TAU,DEG}=A;
const sensor=Object.freeze({width:5280,height:3956,f:3713.29,cx:2647.02,cy:1969.28,k:[-.11257524,.01487443,-.00008572,.0000001,-.02706411],border:.02,cos:.25,mm:[60,40,40,20,20,15,20]});
const reference={A:{n:36,turns:[[14,-9.4,-50],[8,-6.4,-20],[8,-3.6,-20],[14,0,-50]]},
 Y85:{n:26,turns:[[10,0,-31],[11,-9,-18],[8,-15,-45],[16,-17,-55]]}};
const canonical={topR:14,topZ:5,topP:-43,r2:13,z2:9,p2:0,r3:13,z3:14,p3:-2,p4:-56,baseR:13,baseZ:7.5,baseP:-32,g2:0,g3:0,gp:0,join:0};
function observation(T,prior=null){
 if(!Number.isFinite(T)||T<10||T>85)throw Error("标心相对高度超出仿真域");
 if(prior===null)return Object.freeze({T});
 if(Object.keys(prior).sort().join(",")!=="H,h"||!Number.isFinite(prior.H)||!Number.isFinite(prior.h)||prior.H<10||prior.h<2||prior.h>prior.H+.5)throw Error("已知模式只允许输入 H 和 h，挂高不得高于塔身");
 return Object.freeze({T,H:prior.H,h:prior.h});
}
function plan(rule,obs){
 const {T,H,h}=obs;
 const expected=rule.mode==="K"?"H,T,h":"T";
 if(Object.keys(obs).sort().join(",")!==expected)throw Error("规划输入越界");
 observation(T,rule.mode==="K"?{H,h}:null);
 if(rule.baseline){
   if(rule.mode!=="U"||!Object.hasOwn(reference,rule.baseline))throw Error("对照规则无效");
   const q=reference[rule.baseline];
   return {id:rule.id,mode:"U",n:q.n,T,order:true,limit:0,rings:q.turns.map(t=>[t[0],T+t[1],t[2],null])};
 }
 const v=Object.assign({},canonical,rule.policy||{}),n=rule.n;
 if(!Number.isInteger(n)||n<12||n>40)throw Error("站数不在 12 到 40 之间");
 // Keep top and bottom fixed. Move one or both intervening rings using a single supplied coarse centre.
 const index=rule.mode==="K"?clamp(H-h-6,-5,22):clamp((T-35)/3,-5,10);
 const d2=clamp(v.z2+v.g2*index,4,12.5);
 const d3=Math.max(d2+1.25,Math.min(v.z3+v.g3*index,T-v.baseZ-1));
 const pitch=clamp(v.p3-v.gp*index,-31,0);
 const deep=clamp(v.p4+v.join*index,-67,-38);
 const rings=[[v.topR,T+v.topZ,v.topP,null],[v.r2,T-d2,v.p2,null],[v.r3,T-d3,pitch,deep],[v.baseR,v.baseZ,v.baseP,null]];
 if(rule.custom){
   if(rule.mode!=="U"||!Array.isArray(rule.custom)||rule.custom.length!==4)throw Error("自定义参数须为四圈统一规则");
   for(let j=0;j<4;j++){let [r,z,p,q]=rule.custom[j];rings[j]=[r,j===3?z:T+z,p,q]}
 }
 const limit=rule.custom?rings[3][1]+(T-rings[2][1])+1:v.baseZ+v.z3+1;
 // For D20 keep the exact historical definition even outside its ordering range.
 if(!rule.custom&&v.g3===0)rings[2][1]=T-v.z3;
 if(!rings.every(x=>x.slice(0,3).every(Number.isFinite)&&x[0]>=6&&x[0]<=20&&x[1]>0&&x[2]>=-80&&x[2]<=0&&
       (x[3]===null||(Number.isFinite(x[3])&&x[3]>=-80&&x[3]<=0&&Math.abs(x[3]-x[2])>.25))))throw Error("半径、标高或俯仰超出仿真域");
 const order=rings.slice(1).every((x,j)=>rings[j][1]-x[1]>=.999999);
 return {id:rule.id,n,mode:rule.mode,T,rings,order,limit,prior:rule.mode==="K"?{H,h}:null};
}
function shotPattern(route,i,j){
 const [r,z,p,p2]=route.rings[i],n=route.counts?.[i]??route.n;
 const u=(j+.5)/n-.5;
 const k=route.intervals?.[i]??(p2===null?0:1);
 const second=k>0&&j%k===(route.starts?.[i]||0);
 const pitches=second?(route.swaps?.[i]?[p2]:[p,p2]):[p];
 return {radius:r+(route.changes?.[i]||0)*u,height:z-(route.spans?.[i]||0)*u,pitches,second}
}
function stations(route,pose){
 const stops=[],start=pose.start*DEG,dx=pose.offset*Math.cos(pose.bearing*DEG),dy=pose.offset*Math.sin(pose.bearing*DEG);
 const C=[],M=[],frames=[];
 for(let i=0;i<route.rings.length;i++){
   const [r,z,p,p2]=route.rings[i];
   const count=route.counts?.[i]??route.n,phase=route.phases?.[i]||0;
   for(let j=0;j<count;j++){
    const a=start-TAU*(j+phase)/count,ca=Math.cos(a),sa=Math.sin(a);
    const sample=shotPattern(route,i,j);
    const stop=stops.length,center=[dx+sample.radius*ca,dy+sample.radius*sa,sample.height+pose.delta],photos=[];
    for(const angle of sample.pitches){
     const nu=(angle+pose.pitchErr)*DEG,c=Math.cos(nu),s=Math.sin(nu);
     const basis=[-sa,ca,0,-ca*s,-sa*s,-c,-ca*c,-sa*c,s];
     photos.push(frames.length);M.push(...basis);frames.push({center,basis,stop,ring:i,station:j,pitch:angle,radius:sample.radius});
    }
    stops.push({center,photos,ring:i,station:j,radius:sample.radius,alternate:sample.second});C.push(...center);
   }
 }
 return {stops,frames,C:new Float64Array(C),M:new Float64Array(M)};
}
function trajectoryCost(p,q,reset=0){
 let n=0,photos=0,L=0,pitch=0,curve=0,prev=[0,0,p.T],highestStep=0;
 for(const [i,[r,z,first,second]] of p.rings.entries()){
  const count=p.counts?.[i]??p.n,phase=p.phases?.[i]||0;
  for(let j=0;j<count;j++){
   const shot=shotPattern(p,i,j),h=shot.height,rad=shot.radius;
   const a=-TAU*(j+phase)/count,now=[rad*Math.cos(a),rad*Math.sin(a),h],d=Math.hypot(now[0]-prev[0],now[1]-prev[1],now[2]-prev[2]);
   n++;photos++;L+=d;curve+=d**q;highestStep=Math.max(highestStep,d);
   if(shot.pitches.length>1){pitch+=(second<first?2.2:3.6)+reset;photos++}
   prev=now;
  }
 }
 const k=(271/70-229/70)/(2.4259581791097755**q-1.4110380722014797**q),b=229/70-k*1.4110380722014797**q;
 return {value:n*b+1.10*k*curve+pitch,stops:n,photos,L,highestStep,pitch};
}
function cost(p,reset=0){
 const a=plan({id:"A",mode:"U",baseline:"A"},observation(p.T)),v=trajectoryCost(p,.5,reset),w=trajectoryCost(p,1,reset);
 const root=100*v.value/trajectoryCost(a,.5).value,linear=100*w.value/trajectoryCost(a,1).value;
 return {root,linear,min:Math.min(root,linear),max:Math.max(root,linear),stops:v.stops,photos:v.photos,L:v.L,maxStep:v.highestStep};
}
function scenario(s,extra={}){
 const x={start:25,offset:.6,bearing:65,pitchErr:0,delta:0,gap:3,...extra};
 x.T=s.top+x.gap-x.delta;
 return x;
}
function makePlan(r,pose,H,h){return plan(r,observation(pose.T,r.mode==="K"?{H,h}:null))}
Object.assign(A,{sensor,canonical,observation,plan,shotPattern,stations,trajectoryCost,cost,scenario,makePlan});
})(globalThis);
