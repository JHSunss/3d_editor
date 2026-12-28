/* Preserve the pre-flight physical surface order when different JS engines disagree on near-tied centroids.
No score, view or exposure data are supplied. Unrecognized or changed geometry keeps its native spatial ordering. */
(function(A){
"use strict";
function canonicalOrder(s,m,keys){
  const c=s.config,code=c.id+"_"+(c.frame8||"plain"),entry=A.order8data?.[code];
  if(!entry||entry.n!==m.owner.length||Object.keys(entry.c).length!==Object.keys(c).length||
     Object.keys(entry.c).some(k=>JSON.stringify(entry.c[k])!==JSON.stringify(c[k])))return null;
  const n=entry.n,x=new Int32Array(6*n),offset=entry.o;
  for(let i=0;i<x.length;i++)x[i]=Math.floor(keys[i]*173205.08075688773+offset);
  const cmp=(a,b)=>{
     const p=6*a,q=6*b;
     return s.parts[m.owner[a]].zone-s.parts[m.owner[b]].zone||x[p+2]-x[q+2]||x[p]-x[q]||x[p+1]-x[q+1]||
          x[p+5]-x[q+5]||x[p+3]-x[q+3]||x[p+4]-x[q+4]||a-b
  };
  const reference=Uint32Array.from({length:n},(_,j)=>j);reference.sort(cmp);
  const result=reference.slice(),bytes=atob(entry.p);let j=0,i=-1;
  function take(){
     let v=0,k=0,c;
     do{c=bytes.charCodeAt(j++);if(k>28||Number.isNaN(c))throw Error("排序索引损坏");
     v+=(c&127)*2**k;k+=7}while(c&128);return v
  }
  while(j<bytes.length){
    i+=take();const d=take(),idx=i+((d&1)?-(d+1)/2:d/2);
    if(i<0||i>=n||idx<0||idx>=n)throw Error("排序索引超出几何范围");
    result[i]=reference[idx]
  }
  const ranks=new Int32Array(n).fill(-1);
  for(let k=0;k<n;k++){
     if(ranks[result[k]]>=0)throw Error("三角面索引重复");
     ranks[result[k]]=k
  }
  return ranks
}
Object.assign(A,{canonicalOrder})
})(globalThis.Tower);
