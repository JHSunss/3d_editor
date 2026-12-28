/* Equal semantic and composite-unit budgets. Every draw is independent of route identifiers. */
(function(G){
"use strict";
const A=G.Tower,{sub,add,mul,dist,len,cross,unit,random,zones}=A;
function samples(scene,m,budget,seed){
 const rand=random(seed),size=budget*7;
 const P=new Float64Array(3*size),N=new Float64Array(3*size),face=new Int32Array(size),
       zone=new Int32Array(size),object=new Int32Array(size),V=m.V,F=m.F;
 const get=i=>[V[3*i],V[3*i+1],V[3*i+2]];
 const S=[];
 for(let z=0;z<7;z++){
   const choices=[];
   for(let j=0;j<scene.parts.length;j++)if(scene.parts[j].zone===z)choices.push(j);
   if(!choices.length)throw Error("缺少分区 "+zones[z]);
   for(let j=choices.length-1;j>0;j--){
     const y=Math.floor(rand()*(j+1)),tmp=choices[j];choices[j]=choices[y];choices[y]=tmp;
   }
   for(let j=0;j<budget;j++){
    const i=choices[j%choices.length];let weights=S[i];
    if(!weights){
      weights=[];let total=0;
      for(let f=m.fo[i];f<m.fo[i+1];f++){
        const a=get(F[3*f]),b=get(F[3*f+1]),c=get(F[3*f+2]);
        total+=len(cross(sub(b,a),sub(c,a)));
        weights.push(total);
      }
      S[i]=weights;
    }
    const r=rand()*weights.at(-1);
    let lo=0,hi=weights.length-1;
    while(lo<hi){const b=(lo+hi)>>1;if(weights[b]<=r)lo=b+1;else hi=b}
    const f=m.fo[i]+lo;
    const a=get(F[3*f]),b=get(F[3*f+1]),c=get(F[3*f+2]),n=unit(cross(sub(b,a),sub(c,a)));
    const u=Math.sqrt(rand()),w=rand(),p=add(mul(a,1-u),add(mul(b,u*(1-w)),mul(c,u*w)));
    const k=z*budget+j;zone[k]=z;object[k]=i;face[k]=f;P.set(p,3*k);N.set(n,3*k);
   }
 }
 return {P,N,face,zone,object,budget,seed};
}
function targets(scene){
 const out=new Float64Array(3*512);
 for(let i=0;i<512;i++){
   const a=A.TAU*A.probes[3*i],r=6+16*A.probes[3*i+1];
   out[3*i]=Math.cos(a)*r;out[3*i+1]=Math.sin(a)*r;out[3*i+2]=.5+(scene.top+9.5)*A.probes[3*i+2];
 }
 return out;
}
Object.assign(A,{samples,targets});
})(globalThis);
