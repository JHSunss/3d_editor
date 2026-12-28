"use strict";
const A=require("../src/kernel"),fs=require("fs"),path=require("path"),assert=require("node:assert/strict");
process.chdir(path.dirname(__dirname));fs.mkdirSync("cache/bridge",{recursive:true});
const read=f=>JSON.parse(fs.readFileSync(f,"utf8"));
const group=process.argv[2]||"blind7",file=process.argv[3]||"freeze7";
const list=read("data/"+group+".json");
const selected=read("rules/"+file+".json");
const menu=Array.isArray(selected)?selected:selected.menu;
let blocked=0;
for(const rule of menu){
 const obs=A.observation(47,rule.mode==="K"?{H:41,h:31}:null);
 for(const bad of ["count","quantity","yaw","sector","azimuth","layout","ID","target","type","levels","mesh","offset","cam","label","bearing","delta","speed"]){
    assert.throws(()=>A.scheduled(rule,{...obs,[bad]:1}));blocked++;
 }
 if(rule.mode==="U"){assert.throws(()=>A.scheduled(rule,{...obs,H:41,h:34}));blocked++}
 else{assert.throws(()=>A.scheduled(rule,{T:47}));blocked++}
}
const dest="cache/bridge/"+group+"_"+file;
const binary=fs.openSync(dest+".bin","w"),meta=fs.openSync(dest+".jsonl","w");
let total=0;
for(const scene of list){
 for(const [j,pose] of scene.poses.entries()){
   const c=scene.config,T=c.H+c.tip+pose.gap-pose.delta;
   for(const rule of menu){
     const obs=A.observation(T,rule.mode==="K"?scene.prior:null);
     const route=A.scheduled(rule,obs),shot=A.stations(route,pose),e=A.cost(route);
     assert.equal(shot.stops.length,e.stops);
     assert.equal(shot.frames.length,e.photos);
     assert.equal(new Set(shot.stops.map(v=>v.center.map(y=>y.toFixed(7)).join(","))).size,e.stops);
     for(const [i,s] of shot.stops.entries()){
        assert.equal(i,A.ringStart(route,s.ring)+s.station);
        for(const a of s.photos)assert.deepEqual(shot.frames[a].center,s.center);
        const t=A.shotPattern(route,s.ring,s.station);
        assert.equal(t.pitches.length,s.photos.length);
     }
     fs.writeSync(meta,JSON.stringify({name:c.id,index:j,key:rule.id,counts:route.counts||Array(route.rings.length).fill(route.n),cost:e,order:route.order,blocked})+"\n");
     fs.writeSync(binary,Buffer.from(shot.C.buffer));fs.writeSync(binary,Buffer.from(shot.M.buffer));
     total++;
   }
 }
}
fs.closeSync(binary);fs.closeSync(meta);console.log(group,file,total,blocked)
