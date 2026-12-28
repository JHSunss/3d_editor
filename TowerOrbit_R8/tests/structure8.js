"use strict";
const A=require("../src/kernel"),fs=require("fs"),assert=require("node:assert/strict"),hash=require("node:crypto"),path=require("path");
process.chdir(path.dirname(__dirname));
const get=k=>JSON.parse(fs.readFileSync("data/"+k+".json","utf8"));
const fresh=get("frame8"),base=get("twin8");
function disk(s){
 const v=A.generate(s);
 assert(v.audit.pass);
 const list=v.scene.parts;
 const units=Object.fromEntries(list.map(p=>[p.id,p]));
 return {v,list,units}
}
const rows=[];
for(let i=0;i<fresh.length;i++){
 const a=fresh[i],b=base[i];const q=structuredClone(a),kit=q.config.frame8;delete q.config.frame8;assert.deepEqual(q,b);
 const f=disk(a.config),g=disk(b.config),changed=[],added=[];
 for(const obj of g.list){
   const r=f.units[obj.id];assert(r&&r.kind===obj.kind);
   if(!r.extended){assert.deepEqual(r.shapes,obj.shapes);continue}
   assert(r.kind==="crossarm");assert.deepEqual(r.shapes[0],obj.shapes[0]);
   assert(r.shapes[1].d[2]>obj.shapes[1].d[2]);assert(r.lateral.length===2);
   changed.push(obj.id)
 }
 const vals=[];
 for(const obj of f.list){
   if(obj.extended)vals.push(obj.shapes[1].d[2]);
   if(g.units[obj.id])continue;
   assert(obj.id.startsWith("SPARE-")&&obj.kind==="pole");
   assert(obj.links.length===2&&obj.links[0].host!==obj.links[1].host);
   assert(obj.links.every(l=>f.units[l.host].extended && A.dist(l.p,f.units[l.host].axis[1])>.45));
   added.push(obj.id);
 }
 assert(changed.length===2*f.v.scene.frameKit.count);
 assert(kit==="wide"?added.length===0:added.length===changed.length/2);
 const env=s=>s.list.filter(o=>o.zone===3).length;
 assert(env(f)===env(g));
 rows.push({site:a.config.id,kit,extended:changed.length,spare:added.length,devices:env(f),minWidth:Math.min(...vals),maxWidth:Math.max(...vals),
     originalTriangles:g.v.m.F.length/3,frameTriangles:f.v.m.F.length/3,unchanged: g.list.length-changed.length,valid:true})
}
fs.writeFileSync("reports/structure8.json",JSON.stringify(rows,null,2));console.log(rows.length,rows.reduce((q,r)=>q+r.extended,0),rows.reduce((q,r)=>q+r.spare,0));
