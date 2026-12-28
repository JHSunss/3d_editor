/* R7 station generator shared by the standalone lab, CLI cameras and test suite.
   Only T, plus H/h in the prior-enabled branch, are available here. */
(function(A){
"use strict";
const before=A.scheduled,{clamp}=A;
function configRoute(def,obs){
 if(!def.rings7)return before(def,obs);
 const {T,H,h}=obs,mode=def.mode;
 if(!["U","K"].includes(mode)||Object.keys(obs).sort().join(",")!==(mode==="K"?"H,T,h":"T"))throw Error("航线只能读取登记的先验");
 A.observation(T,mode==="K"?{H,h}:null);
 const useHigh=!!def.alt&&T>=def.trigger;
 const bands=useHigh?def.alt:def.rings7;
 if(!Array.isArray(bands)||bands.length<3||bands.length>5)throw Error("每条航线需有 3 至 5 圈");
 const x=clamp((T-35)/3,-5,10),g=mode==="K"?clamp(H-h-6,-5,22):0;
 const counts=[],rings=[],spans=[],changes=[],phases=[],intervals=[],starts=[],swaps=[];
 let cap=T+15;
 for(const [i,b] of bands.entries()){
   const n=b.n,r=b.r,dr=b.dr??0,span=b.span??0,last=i===bands.length-1;
   if(!Number.isInteger(n)||n<8||n>40)throw Error("每圈需 8 至 40 个等角停点");
   if(![r,b.z,b.p,dr,span,b.phase??0].every(Number.isFinite)||r-Math.abs(dr)/2<8-1e-8||r+Math.abs(dr)/2>17.500001||span<0||span>25||Math.abs(b.phase||0)>1.)throw Error("检查半径、径向变化、垂直跨度与错相");
   if(mode==="U"&&(b.gh||b.ph))throw Error("通用方案不能读取 H 或 h");
   let z;
   if(last){
      if(span!==0||b.z<4.5||b.z>20)throw Error("底圈相对起飞点定高，仿真域 4.5 至 20 m");
      z=b.z;
   }else if(b.blend!==undefined)z=bands.at(-1).z+b.blend*(cap-bands.at(-1).z);
   else{
     z=T+b.z+(b.gx||0)*x+(b.gh||0)*g;
     if(!def.manual&&(b.fit||i===bands.length-2)){
         const margin=i+2<bands.length?3:1;
         z=Math.min(cap-1.25-span/2,Math.max(z,bands.at(-1).z+margin+span/2))
     }
   }
   if(!Number.isFinite(z)||z-span/2<=0||z+span/2>T+30)throw Error("高度超出仿真域");
   const p=clamp(b.p+(b.px||0)*x+(b.ph||0)*g,-78,0);
   const step=b.every??0,s=b.start??0,rev=!!b.replace;
   const other=step?clamp(b.second+(b.bx||0)*x,-78,0):null;
   if(!Number.isInteger(step)||step<0||!Number.isInteger(s)||step&&(!Number.isFinite(other)||Math.abs(other-p)<=.1||(!rev&&other>=p)||n%step!==0||s<0||s>=step))throw Error("周期需整除停点数，双拍的第二张需要更向下");
   counts.push(n);rings.push([r,z,p,other]);spans.push(span);changes.push(dr);
   phases.push(b.phase||0);starts.push(s);swaps.push(rev);intervals.push(step);
   cap=z-span/2;
 }
 const order=rings.slice(1).every((b,i)=>rings[i][1]-spans[i]/2-b[1]-spans[i+1]/2>=.999999);
 // Remove a single component only after applying the same centre-height clips as the frozen rule.
 if(def.contrast?.includes("flat"))spans.fill(0);
 if(def.contrast?.includes("fixed_radius"))changes.fill(0);
 if(def.contrast?.includes("phase0"))phases.fill(0);
 return {id:def.id,mode,n:counts[0],T,prior:mode==="K"?{H,h}:null,counts,rings,spans,changes,phases,intervals,starts,swaps,order,useHigh};
}
function freezeGeometry(route){
 const source=route.rings.map(([r,z,p,q],j)=>{
   const last=j===route.rings.length-1;
   const v={n:A.ringLength(route,j),r,z:last?z:z-route.T,p,span:route.spans?.[j]||0,dr:route.changes?.[j]||0,phase:route.phases?.[j]||0};
   if(q!==null)Object.assign(v,{second:q,every:route.intervals?.[j]||1,start:route.starts?.[j]||0,replace:!!route.swaps?.[j]});
   return v;
 });
 return {id:"CUSTOM7",mode:"U",manual:true,rings7:source}
}
Object.assign(A,{scheduled:configRoute,freezeGeometry})
})(globalThis.Tower);
