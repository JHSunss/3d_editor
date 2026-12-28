const fs=require("fs");const A=require("../src/kernel");require("../src/rays");require("../src/extra_probes");
if(fs.existsSync("data/stable_order8.json"))A.order8data=JSON.parse(fs.readFileSync("data/stable_order8.json"));
let v=JSON.parse(fs.readFileSync("data/blind8.json","utf-8"))[49],q=JSON.parse(fs.readFileSync("rules/freeze8.json","utf-8")).menu.find(q=>q.id==="R7U");
const s=A.generate(v.config),tree=A.makeBVH(s.m),basis=A.prepareArea(s.scene,s.m),draw=A.areaDraw(basis,2048,v.areaSeed,"macro");
const outer=A.areaDomain(s.scene,draw,tree,2048),pose=A.scenario(s.scene,v.poses[2]),r=A.scheduled(q,A.observation(pose.T));
const report=A.evaluate(s.scene,tree,draw,outer,r,pose);
console.log(v.config.id,pose.T,report.groups[2]);
fs.writeFileSync("cache/draw8.json",JSON.stringify({P:Array.from(draw.P),face:Array.from(draw.face),mask:Array.from(outer),state:Array.from(report.result)}));
