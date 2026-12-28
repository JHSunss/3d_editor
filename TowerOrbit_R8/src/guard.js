/* Separately labelled R5 sensitivity experiment, developed after the first paired replay.
   It does not change either locked primary rule. */
(function(G){
 "use strict";
 const A=G.Tower;
 // Blend only the two interior rings. The two reference policies have exactly the same plane count.
 function guard(universal,known,obs){
   const {H,h,T}=obs;
   if(Object.keys(obs).sort().join(",")!=="H,T,h")throw Error("先验字段越界");
   if(universal.n!==20||known.n!==20||universal.id!=="U20"||known.id!=="K20")throw Error("只适用 U20/K20");
   const u=A.plan(universal,A.observation(T)),k=A.plan(known,A.observation(T,{H,h}));
   const mix=A.clamp((H-h-6)/8,0,1);
   const rings=u.rings.map((r,i)=>r.map((v,j)=>v===null?null:(1-mix)*v+mix*k.rings[i][j]));
   return {id:"Kbuffer",n:20,mode:"K",T,prior:{H,h},mix,
      rings,limit:22.5,order:rings.slice(1).every((r,i)=>rings[i][1]-r[1]>=.999999)};
 }
 A.guard=guard;
})(globalThis);
