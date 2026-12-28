/* Exact counterparts of the Python rules for R6. All schedules are regular within a ring.
   No geometry, equipment labels, noise parameters, or true H/h enter the policy function. */
(function(A){
"use strict";
const {clamp,observation}=A;
function scheduled(policy,obs){
 if(!policy.family6&&["A","Y85"].includes(policy.id))return A.plan({...policy,baseline:policy.id},obs);
 if(!policy.family6)return A.plan(policy,obs);
 const mode=policy.mode,{T,H,h}=obs;
 if(Object.keys(obs).sort().join(",")!==(mode==="K"?"H,T,h":"T"))throw Error("只接受本规则允许的标心与先验读数");
 observation(T,mode==="K"?{H,h}:null);
 const x=clamp((T-35)/3,-5,10),g=mode==="K"?clamp(H-h-6,-5,22):x;
 const alloc=policy.family6==="allocation";
 const z=policy.n;
 const [at,r1,h1,p1]=alloc?policy.a:[z,...policy.top];
 const [au,r2,b2,k2,p2]=alloc?policy.b:[z,...policy.upper];
 const [al,r3,b3,k3,p3,kp,p4,span]=alloc?[...policy.c.slice(0,5),1,...policy.c.slice(5)]:[z,...policy.lower];
 const [ab,r4,h4,pb]=alloc?policy.base:[z,...policy.base];
 const trust=mode==="K"?(alloc?policy.trust:policy.knowledge):0;
 const bridge=alloc?(policy.extra&&T>=policy.extra[0]?policy.extra:null):(policy.bridge?[0,z,...policy.bridge,false]:null);
 const d2=clamp(b2+k2*x,4,12.5);
 const nominal=b3+k3*((1-trust)*.88*x+trust*.8*g);
 const d3=Math.max(d2+1.25+span/2,Math.min(nominal,T-h4-(bridge?(alloc?3:2.5):1)-span/2));
 const primary=clamp(p3-kp*.42*trust*g,alloc?-26:-28,0);
 const next=p4==null||(bridge&&!bridge[5])?null:clamp(p4-.25*(1-trust)*x,-67,alloc?-37:-30);
 const rings=[[r1,T+h1,p1,null],[r2,T-d2,p2,null],[r3,T-d3,primary,next]];
 const counts=[at,au,al],spans=[0,0,span],phases=[0,policy.phase,0];
 if(bridge){
   const [threshold,n,r,w,p]=bridge;
   counts.push(n);rings.push([r,h4+w*(T-d3-span/2-h4),p,null]);spans.push(0);phases.push(policy.phase)
 }
 counts.push(ab);spans.push(0);phases.push(bridge?0:policy.phase);rings.push([r4,h4,pb,null]);
 const order=rings.slice(1).every((b,i)=>rings[i][1]-spans[i]/2-b[1]-spans[i+1]/2>=.999999);
 return {id:policy.id,mode,n:counts[0],counts,rings,spans,phases,order,T,prior:mode==="K"?{H,h}:null}
}
function ringLength(route,i){return route.counts?.[i]??route.n}
function ringStart(route,i){return route.counts?route.counts.slice(0,i).reduce((x,y)=>x+y,0):i*route.n}
Object.assign(A,{scheduled,ringLength,ringStart});
})(globalThis.Tower);
