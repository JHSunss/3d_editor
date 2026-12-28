/* Geometry-only cohorts, committed without consulting any candidate flight results. */
"use strict";
const A=require("../src/kernel"),fs=require("fs"),path=require("path"),crypto=require("crypto"),assert=require("node:assert/strict");
process.chdir(path.dirname(__dirname));
const save=(f,o)=>fs.writeFileSync(f,JSON.stringify(o,null,2)),sha=f=>crypto.createHash("sha256").update(fs.readFileSync(f)).digest("hex");
const all=new Map();
for(const f of ["learn7","blind7","tune7","check7","tall7"]){
 for(const x of JSON.parse(fs.readFileSync("data/"+f+".json")))all.set(x.config.seed,f)
}
function permute(a,r){const b=[...a];for(let j=b.length-1;j>0;j--){const t=Math.floor(r()*(j+1));[b[j],b[t]]=[b[t],b[j]]}return b}
function make(key,prefix,m,seed,baseSeed,n,high=false,stress=false) {
 const rng=A.random(seed),data=[],rejected=[];
 const families=["A3","A4","T3","T4","M1"];
 for(const [x,type] of families.entries()){
   const shuffled=()=>permute(Array.from({length:m},(_,j)=>j),rng);
   const height=shuffled(),hang=shuffled(),levels=shuffled(),boxes=shuffled(),bank=shuffled(),rain=shuffled(),extra=shuffled(),mult=shuffled(),kit=shuffled();
   for(let j=0;j<m;j++){
     const H=A.round((high?46:23)+(height[j]+rng())*(high?14:37)/m,2);
     const unusual=stress===true||(stress==="mixed"&&j%2===1);
     const ratio=unusual?.73+.24*(hang[j]+rng())/m:.54+.36*(hang[j]+rng())/m;
     const count=1+(levels[j]+x)%3,den=1+Number(mult[j]%5===0);
     const cabinets=1+(boxes[j]+x)%6;
     let c;
     for(let q=0;q<32;q++){
       const s=baseSeed+10000*x+40*j+q;
       assert(!all.has(s));all.set(s,key);
       c=A.sampleConfig(type,H,ratio*H,count,s,den,cabinets);
       c.title="R8 · "+A.families[type].name+" "+H+" m";c.id=prefix+"-"+type+"-"+A.index(j+1);
       c.detail=true;c.housing=["mixed","split","shallow","deep","regular","mixed"][(bank[j]+x)%6];
       c.sparse=(extra[j]+x)%3!==1;
       if(type[0]==="A"&&(kit[j]+x)%2===1)c.nodeKit=(kit[j]+x)%4===1?"split":"joined";
       // Deliberate coverage of no, partial, and complete cabinet canopies.
       const style=(rain[j]+x)%4;
       c.canopy=style===0?0:style===1?cabinets:Math.max(0,Math.min(cabinets-1,Math.round(cabinets*(style===2?.37:.69))));
       if(unusual){
          c.frame8=["wide","reserve","double"][(kit[j]+x)%3];
          if(type==="A3"&&c.density===1&&(j+x)%2===0)c.faceTop=true;
       }
       const g=A.generate(c);
       if(g.audit.pass)break;
       rejected.push({id:c.id,seed:c.seed,error:g.audit.errors.slice(0,2)});
       if(q===31)throw Error(c.id);
     }
     const h=(c.levels[0]+c.levels.at(-1))*.5,prior={H:A.round(H+rng()*2-1,1),h:A.round(h+rng()*6-3,1)};
     prior.h=Math.min(prior.h,prior.H);
     // Balance each bias within each site but decouple the relative phase across layouts.
     const lifts=permute([1,3,5],rng),drift=permute([1,1,.35],rng),dz=permute([-2,0,2],rng);
     const poses=lifts.map((gap,i)=>({gap,delta:dz[i],offset:drift[i],bearing:A.round(rng()*360,4),start:A.round(rng()*360,4),pitchErr:A.round(2*rng()-1,4)}));
     assert(poses.every(v=>c.H+c.tip+v.gap-v.delta>20));
     data.push({config:c,prior,poses,areaN:n,areaSeed:2*baseSeed+x*1000+j,shade:c.canopy===0?"none":c.canopy===c.cabs?"all":"some"});
   }
 }
 const f="data/"+key+".json";save(f,data);
 const result={key,hash:sha(f),seed,baseSeed,layouts:data.length,budget:n,rejected,poses:3,
  roofs:Object.fromEntries(["none","some","all"].map(t=>[t,data.filter(x=>x.shade===t).length]))};
 console.log(key,data.length,rejected.length,result.roofs);
 return result;
}
const groups=[
 make("study8","D8",4,86332671,502010011,768,false,"mixed"),
 make("validate8","V8",6,94080290,514200011,1536,false,"mixed"),
 make("blind8","B8",20,221823852,528603011,2048),
 make("frame8","F8",8,491832400,543013011,2048,false,true),
 make("tall8","H8",6,601514739,560370011,2048,true)
];
const plain=JSON.parse(fs.readFileSync("data/frame8.json"));
for(const e of plain){
 delete e.config.frame8;
 // Same ID and seeds across these two matched treatments make all randomness pairable.
 const g=A.generate(e.config);
 assert(g.audit.pass,e.config.id+" counterfactual");
}
save("data/twin8.json",plain);
save("rules/cohorts8.json",{time:new Date().toISOString(),code:sha("tools/cohort8.js"),frames:sha("src/frames8.js"),groups,
 twin:sha("data/twin8.json"),
 controls:"Five balanced families. Each synthetic layout has three crossed poses. Upper-frame stress contains older, higher placement plus paired tests with only the extra frame disabled.",
 prior:"U reads T; K adds H with simulated +/-1m and h with +/-3m rounding/clipping.",
 separation:"study8 development; validate8 selection; blind8 held-out; frame8/twin8 matched stress count as ONE layout set; tall8 extra high cases."});
