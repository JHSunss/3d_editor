"use strict";
const A=require("../src/kernel"),fs=require("fs"),path=require("path");
process.chdir(path.dirname(__dirname));
const locked=JSON.parse(fs.readFileSync("rules/locked.json"));
const readRule=n=>JSON.parse(fs.readFileSync("rules/"+n+".json","utf8").replace(/^\uFEFF/,""));
const policies=[...readRule("follow8").menu,...readRule("freeze8").menu,...readRule("freeze7").menu,...readRule("contrasts7").menu,...readRule("controls"),...readRule("alloc_lock").test_menu];
function scene(input,out){
 const v=input.config||input.generation||input,s=A.generate(v);
 if(!s.audit.pass)throw Error(JSON.stringify(s.audit.errors.slice(0,4)));
 const p=A.scenario(s.scene,input.pose);
 const known=input.known||{H:v.H,h:2*Math.round(s.scene.nominalCenter/2)};
 const n=input.n||20,mode=input.mode||"fixed";
 const policy=mode==="fixed"?(input.fixed==="CUSTOM7"?input.local7:policies.find(x=>x.id===(input.fixed||"C8U"))):mode==="custom"?{id:"MANUAL",mode:"U",n,custom:input.custom}:locked.rules.find(x=>x.id===(mode==="D20"?mode:mode+n));
 if(!policy)throw Error("未定义的规划器");
 if(input.guard)require("../src/guard");
 const set=input.guard&&mode==="K"&&n===20?A.guard(locked.rules.find(t=>t.id==="U20"),policy,A.observation(p.T,known)):A.scheduled(policy,A.observation(p.T,policy.mode==="K"?known:null));
 const bundle=A.cameras(s.scene,set,p);
 fs.mkdirSync(out,{recursive:true});
 fs.writeFileSync(path.join(out,"cameras.json"),JSON.stringify(bundle,null,2));
 fs.writeFileSync(path.join(out,"parts.json"),JSON.stringify(s.scene.parts.map((v,i)=>({id:i+1,instance:v.id,key:v.kind,zone:v.zone+1})),null,2));
 {
  const arrays=[s.m.V,s.m.F,s.m.owner];
  fs.writeFileSync(path.join(out,"mesh.bin"),Buffer.concat(arrays.map(a=>Buffer.from(a.buffer,a.byteOffset,a.byteLength))));
  fs.writeFileSync(path.join(out,"mesh.json"),JSON.stringify(arrays.map(a=>a.length)));
 }
 return bundle;
}
if(process.argv[2]){
 const file=path.resolve(process.argv[2]),input=JSON.parse(fs.readFileSync(file));
 scene(input,path.resolve(process.argv[3]||"cache/custom"));
}else{
 for(const v of [...A.catalog,...A.detailed]){
   const s=scene(v,path.join("cache","catalogue",v.id));
   console.log(v.id,s.plan,s.poses.length)
 }
}
