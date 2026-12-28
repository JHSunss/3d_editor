/* Headless R6 geometry builder. Emits full occlusion triangles and the geometric primitives
   needed to identify parallel fin banks; the planner is not run in this program. */
"use strict";
const A=require("../src/kernel"),fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
process.chdir(path.dirname(__dirname));
const read=k=>JSON.parse(fs.readFileSync(k,"utf8"));
const save=(k,v)=>fs.writeFileSync(k,JSON.stringify(v));
function writeScene(c,folder,refresh=false){
 if(!/^[\w-]{1,48}$/.test(c.id))throw Error("Bad id");
 const stem=path.join(folder,c.id);
 const payload=JSON.stringify(c);
 const tag=crypto.createHash("sha256").update(payload).update(ver).update(c.frame8?frameDigest:"").digest("hex");
 if(!refresh&&fs.existsSync(stem+".json")&&fs.existsSync(stem+".bin")){
   const old=read(stem+".json");
   if(old.signature===tag&&old.bytes===fs.statSync(stem+".bin").size)return old
 }
 const {scene:s,m,audit}=A.generate(c);
 if(!audit.pass)throw Error(c.id+" "+JSON.stringify(audit.errors.slice(0,3)));
 const pieces=[];
 s.parts.forEach((p,i)=>{
    if(!["radio","panel"].includes(p.kind))return;
    if(p.shapes.some(b=>b.kind!=="box")||m.fo[i+1]-m.fo[i]!==12*p.shapes.length)throw Error(p.id+" unsupported hardware");
    const b=p.shapes[0];
    pieces.push({i,axis:b.ax,center:b.c,size:b.d,shape:p.variant||p.kind,
        fin:p.shapes.slice(1).map(q=>[...q.c,...q.d])});
 });
 const arrays=[m.V,m.F,m.fo,m.owner];
 const bytes=arrays.reduce((n,a)=>n+a.byteLength,0);
 const meta={id:s.id,signature:tag,bytes,config:s.config,steel:s.steel,top:s.top,center:s.nominalCenter,
     audit,triangles:m.F.length/3,vertices:m.V.length/3,units:s.parts.length,
     ids:s.parts.map(q=>q.id),kinds:s.parts.map(q=>q.kind),zones:s.parts.map(q=>q.zone),pieces};
 fs.writeFileSync(stem+".bin",Buffer.concat(arrays.map(t=>Buffer.from(t.buffer,t.byteOffset,t.byteLength))));
 save(stem+".json",meta);
 return meta;
}
const gen=crypto.createHash("sha256");
for(const tag of ["geometry","site","catalog","detail","nodes","housings","validate"])gen.update(fs.readFileSync("src/"+tag+".js"));
const ver=gen.digest("hex");
const frameDigest=crypto.createHash("sha256").update(fs.readFileSync("src/frames8.js")).digest("hex");
function build(set){
 const folder="cache/mesh/"+set;
 fs.mkdirSync(folder,{recursive:true});
 let source=set==="library"?read("data/layout_plan.json"):read("data/"+set+".json");
 if(set==="nodes")source=source.map(c=>c.config||c);
 const summary=[];
 for(const entry of source){
    const c=entry.config||entry;
    const meta=writeScene(c,folder,process.argv.includes("--refresh"));
    summary.push({id:c.id,type:c.type,signature:meta.signature,objects:meta.units,faces:meta.triangles,valid:meta.audit.pass});
 }
 save(folder+"/manifest.json",summary);
 console.log(set,summary.length,summary.reduce((a,g)=>a+g.faces,0));
}
if(require.main===module)for(const set of process.argv.slice(2).filter(k=>!k.startsWith("--")))build(set);
module.exports={build,writeScene};
