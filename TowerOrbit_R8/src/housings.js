/* Optional diagnostic family. The canonical simple and detailed generators are frozen.
The new envelope budget includes the fins within the original local housing depth.
All mounting planes, clamps, ports, cables, other occluders and component IDs are retained. */
(function(G){
"use strict";
const A=G.Tower,before=A.create,{box,sub,dot,dist,unit,mad,random,up}=A;
const housings={
 legacy:{name:"原细化版 · 外加散热片"},
 smooth:{name:"等厚 · 箱体平壳对照",depth:0,n:0},
 shallow:{name:"等厚 · 27 列浅鳍",depth:.018,n:27,rib:.0038},
 regular:{name:"等厚 · 21 列中鳍",depth:.036,n:21,rib:.0045},
 split:{name:"等厚 · 14 列上下分段",depth:.035,n:14,rib:.006,split:true},
 deep:{name:"等厚 · 19 列深鳍",depth:.047,n:19,rib:.005},
 mixed:{name:"等厚 · 各箱体混装"}
};
function fitHousing(p,key){
 const h=housings[key],b=p.shapes[0],[D,W,H]=b.d;
 const base=p.links[0].p,dir=unit(sub(b.c,base)),lateral=b.ax[1];
 if(Math.abs(dot(dir,b.ax[0]))<.999999||Math.abs(dist(base,b.c)-D/2)>1e-6)throw Error("箱体未挂在基准安装面 "+p.id);
 const depth=h.depth;
 const main=box(mad(base,dir,(D-depth)/2),[D-depth,W,H],b.ax);
 const pieces=[main];
 for(let i=0;i<h.n;i++){
   const t=((i/(h.n-1))-.5)*(h.split?.82:.88)*W;
   const center=mad(mad(base,dir,D-depth/2),lateral,t);
   for(const s of h.split?[-1,1]:[0]){
     const pos=up(center,s*.235*H);
     pieces.push(box(pos,[depth,h.rib,h.split?.432*H:H-.033],b.ax))
   }
 }
 p.shapes=pieces;p.finCount=pieces.length-1;p.surfaceVariant=key;
 p.assumed=true;p.evidence=["BOX","PROFILE"];p.totalLocalSize=[D,W,H];
 p.note="仿真构件。"+h.name+"，安装面至外缘 "+Math.round(1000*D)+" mm。散热结构为假设。"+(p.portsKnown===false?"端口去向未确定。":"");
}
function removeAux(s,seed){
 // Vacant attachment bays. Never prune a real source part or change a flight to match the loadout.
 const rng=random(seed+816301),drop=new Set();
 for(const p of s.parts){
    if(p.id.startsWith("RRX-")&&rng()<.43){
       drop.add(p.id);drop.add("REAR-"+p.id.slice(4))
    }
    if(p.id.startsWith("FLAT-")&&rng()<.43){
       const k=p.id.slice(5);
       for(const id of [p.id,"AUX-MST-"+k,"AUX-FIX-"+k+"U","AUX-FIX-"+k+"L"])drop.add(id)
    }
 }
 for(const q of s.layers)for(const k of ["short","boxes"])if(q[k])q[k]=q[k].filter(id=>!drop.has(id));
 s.parts=s.parts.filter(p=>!drop.has(p.id));
 if(s.parts.some(p=>p.links.some(q=>drop.has(q.host))))throw Error("存在已移除的支承");
 s.vacant=Array.from(drop);
}
function create(input){
 const key=input.housing??"legacy";
 if(typeof key!=="string"||!Object.hasOwn(housings,key))throw Error("未知的箱体细节配置");
 if(input.sparse!=null&&typeof input.sparse!=="boolean")throw Error("附加挂装参数无效");
 const s=before(input);
 if(!input.detail||key==="legacy"&&!input.sparse)return s;
 if(input.sparse)removeAux(s,input.seed);
 if(key!=="legacy"){
    const mix=random(input.seed+941729),bank=["shallow","regular","split","deep"];
    for(const p of s.parts)if(p.kind==="radio"){
      const k=key==="mixed"?bank[Math.floor(mix()*bank.length)]:key;
      fitHousing(p,k);
    }
 }
 s.version="towerlab/1.2";
 return s;
}
Object.assign(A,{housings,create});
})(globalThis);
