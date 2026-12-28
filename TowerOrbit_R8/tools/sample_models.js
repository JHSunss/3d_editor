/* Export illustrative examples. The numerical archive contains all trials. */
"use strict";
const A=require("../src/kernel"),fs=require("fs"),path=require("path"),assert=require("node:assert/strict");
require("../src/export");
process.chdir(path.dirname(__dirname));
const read=f=>JSON.parse(fs.readFileSync(f,"utf8"));
const samples=[
 ["confirm8","N8-T4-03",1,"C8U","四圈低段恢复机柜区"],
 ["confirm8","N8-M1-07",3,"C8U","四圈低段恢复设备边界"],
 ["confirm8","N8-A4-02",3,"C8U","对比 MixU 唯一失守，机柜区"],
 ["confirm8","N8-T4-16",2,"C8U","高塔改用三圈后支架通过"],
 ["confirm8","N8-A3-12",1,"C8K","塔高与挂高辅助恢复支架"],
 ["confirm8","N8-A4-01",1,"C8K","已知参数版的塔身覆盖反例"],
 ["blind8","B8-T3-15",2,"B8U","低标心四圈恢复设备边界"],
 ["blind8","B8-A4-10",1,"B8U","高标心三圈恢复塔身"],
 ["blind8","B8-A4-15",3,"B8K","先验分支恢复支架"],
 ["blind8","B8-T3-01",3,"B8U","标心 42.6 m，支架失守"],
 ["blind8","B8-A3-02",1,"B8U","机柜区失守"],
 ["frame8","F8-A4-02",3,"B8U","扩展横担与预留抱杆"],
 ["frame8","F8-M1-07",1,"B8U","扩展支架单管塔"],
 ["frame8","F8-T4-08",2,"B8U","四腿钢管与延长横担"]
];
const menu=[...read("rules/follow8.json").menu,...read("rules/freeze8.json").menu];
const entries=[];
fs.mkdirSync("examples",{recursive:true});
for(const [group,id,j,policy,hypothesis] of samples){
 const obj=read("data/"+group+".json").find(v=>v.config.id===id);
 const recipe=menu.find(v=>v.id===policy);
 const params={version:"TowerOrbit-R8",local7:null,metric:"macro",side:"shell24",fixed:policy,config:obj.config,pose:obj.poses[j-1],known:obj.prior,n:((recipe.alt&&obj.config.H+obj.config.tip+obj.poses[j-1].gap-obj.poses[j-1].delta>=recipe.trigger)?recipe.alt:recipe.rings7)[0].n,mode:"fixed",
    custom:[[14,5,-43,null],[13,-9,0,null],[13,-14,-2,-56],[14,7.5,-28,null]],budget:obj.areaN,drawSeed:obj.areaSeed,probes:2048,replica:id+" · 扰动 "+j+" · 2048 点 / 2048 探针",guard:false};
 const {scene:s,m,audit}=A.generate(params.config);assert(audit.pass);
 const dir="models/"+s.id+"/";
 fs.mkdirSync(dir,{recursive:true});
 const write=(f,v)=>fs.writeFileSync(f,JSON.stringify(v,null,2));
 const file="examples/"+id+"-"+j+"_"+policy+".json";write(file,params);
 fs.writeFileSync(dir+s.id+".glb",A.glb(s,m));fs.writeFileSync(dir+s.id+".ifc",A.ifc(s,m));
 fs.writeFileSync(dir+"structured_scene.json",JSON.stringify(A.structured(s)));
 write(dir+"validation.json",audit);write(dir+"parameters.json",params);
 const p=A.scenario(s,params.pose);
 for(const key of new Set([policy,"MixU","R7U","F8U",...(group==="confirm8"?["B8U","C8U","C8K"]:[])])){
    const rule=menu.find(v=>v.id===key);
    const flight=A.scheduled(rule,A.observation(p.T,rule.mode==="K"?params.known:null));
    write(dir+(key===policy?"cameras":"cameras_"+key)+".json",A.cameras(s,flight,p))
 }
 write(dir+"parts.json",s.parts.map((v,i)=>({id:i+1,instance:v.id,key:v.kind,zone:v.zone+1})));
 entries.push({id,group,case:id+"-"+j,file,dir,policy,hypothesis,faces:m.F.length/3,parts:s.parts.length});
 console.log(id,s.parts.length,m.F.length/3,policy)
}
fs.writeFileSync("data/example_index.json",JSON.stringify(entries,null,2));
