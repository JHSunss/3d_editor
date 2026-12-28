/* Standalone offline client. The separate .js files are assembled by tools/build.py. */
(function(G){
"use strict";
const A=G.Tower,$=k=>document.getElementById(k),DB=JSON.parse($("payload").textContent);
const esc=v=>String(v).replace(/[&<>"']/g,x=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[x]));
const num=(n,d=1)=>Number(n).toFixed(d),pc=n=>num(n)+"%",signal=(k,x)=>'<div class="statline"><span>'+k+'</span><b>'+x+'</b></div>';
const opt=(v,label)=>'<option value="'+esc(v)+'">'+esc(label)+'</option>';
const tags=["站坪","机柜","塔身","设备","支架","线缆","塔顶"],families=A.families;
const presets=[...A.catalog,...A.detailed],rules=DB.rules;
let M={sample:null,y:null,pose:{start:25,offset:.6,bearing:65,pitchErr:0,delta:0,gap:3},
       prior:null,choice:"U",route:null,answer:null,draw:null,frame:0,ring:0,station:0,exposure:0,
       tab:"experiment",fixed:"C8U",local7:null,metric:"macro",side:"shell24",v:0,view:"all",mode:0,preview:true,n:20,budget:512,probes:512,drawSeed:0,replica:null,comparison:null,dirty:false,
       error:null,custom:[[14,5,-43,null],[13,-9,0,null],[13,-14,-2,-56],[13,7.5,-32,null]],altView:false};
const recipeList=DB.policies,ruleById=name=>name==="CUSTOM7"?M.local7:recipeList.find(x=>x.id===name);
const metricName={unit:"构件等权",raw:"真实面积",macro:"外形面积"};
const view=G.bootView({setStop,select:component}),V=view.v;
let worker=null,version=0,lastWorker=0,workerURL=null,timer=0;
const fields=["H","tip","base","neck","bays","az","sector","density","panel","mount","cabs","canopy","platform","feed","pad","straight","seed","detail","dish","refined","faceTop","levels","type","housing","sparse","nodeKit","frame8"];
function notify(text){$("message").textContent=text;$("message").hidden=false;clearTimeout(timer);timer=setTimeout(()=>$("message").hidden=true,3500)}
function chip(id,choices,active,callback){
  $(id).innerHTML=choices.map(([key,text])=>'<button data-value="'+esc(key)+'" aria-pressed="'+(String(key)===String(active))+'">'+esc(text)+'</button>').join("");
  $(id).onclick=ev=>{const b=ev.target.closest("button");if(!b)return;callback(b.dataset.value)};
}
function press(id,x){for(const b of $(id).children)b.setAttribute("aria-pressed",String(b.dataset.value===String(x)))}
function open(title,body){
 $("dialogTitle").textContent=title;$("dialogBody").innerHTML=body;
 if(!$("modal").open)$("modal").showModal();
 $("modal").scrollTop=0;
}
function close(){$("modal").close()}
$("close").onclick=close;
$("modal").onclick=e=>{if(e.target===$("modal"))close()};
function download(name,data,type){
 const a=document.createElement("a"),url=URL.createObjectURL(new Blob([data],{type:type||"application/octet-stream"}));
 a.href=url;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),8000)
}
function showTab(tab){
 if(!["work","library","experiment","qa"].includes(tab))return;
 M.tab=tab;
 for(const b of document.querySelectorAll("nav button")){if(b.dataset.tab===tab)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current")}
 for(const p of document.querySelectorAll("main"))p.hidden=p.id!==tab;
 if(tab==="library")library();
 if(tab==="experiment")G.meterReport(DB,A);
 if(tab==="qa")G.auditReport(DB,A,M.y);
 if(tab==="work"){
    view.resize();
    if(M.route&&!M.answer&&!M.busy){clearTimeout(lastWorker);lastWorker=setTimeout(()=>calculate(false),130)}
 }
 $("save").textContent=tab==="experiment"?"结果 CSV ↓":"导出 ↗";
 window.scrollTo(0,0);
}
document.querySelector("nav").onclick=e=>{const t=e.target.closest("button");if(t)showTab(t.dataset.tab)};
$("auditBadge").onclick=()=>showTab("qa");
function library(){
 if($("cards").children.length)return;
 $("cards").innerHTML=presets.map(c=>{
    const info=DB.inventory.find(v=>v.id===c.id);
    return '<article class="card"><button class="thumb" data-load="'+c.id+'"><img alt="'+esc(c.title)+' 三维实体投影" src="data:image/webp;base64,'+DB.thumbs[c.id]+'"><span>'+c.id+'</span><small>'+info.objects+' 构件</small></button><div class="cardTile"><h3>'+esc(c.title)+'</h3><p>'+families[c.type].name+'　·　钢顶 '+c.H+' m　·　'+c.levels.length+' 层</p><p>挂高 '+c.levels.join(' / ')+' m</p><div class="row"><button data-load="'+c.id+'" class="light">载入工作台</button><button class="text-btn" data-ifc="'+c.id+'">下载 IFC4 ↓</button></div></div></article>'
 }).join("");
}
document.body.addEventListener("click",ev=>{
 const b=ev.target.closest("button");if(!b)return;
 if(b.dataset.load){loadPreset(b.dataset.load);showTab("work")}
 if(b.dataset.ifc){const y=A.generate(presets.find(v=>v.id===b.dataset.ifc));if(y.audit.pass)download(y.scene.id+".ifc",A.ifc(y.scene,y.m),"application/x-step")}
 if(b.dataset.jump)showTab(b.dataset.jump)
});
$("housing").innerHTML=Object.entries(A.housings).map(([id,v])=>opt(id,v.name)).join("");
$("nodeKit").innerHTML=Object.entries(A.nodeKits).map(([id,v])=>opt(id,v)).join("");
function hardwareNote(){
 $("housingPanel").hidden=!$("detail").checked;
 const v=$("housing").value;
 $("housingNote").textContent=(v==="legacy"?"原细化样板在箱体外追加散热片。":"等厚组固定安装面到散热结构最外缘的距离，主箱体 186 mm，附箱体 162 mm。")+
 ($("sparse").checked?"根据种子对每个附加箱体和短板独立留空，主板位置保留。":"不改变已有短板或附属箱体的数量。")
}
for(const k of ["housing","sparse","detail"])$(k).addEventListener("change",hardwareNote);
function fill(c){
 M.sample=JSON.parse(JSON.stringify(c));
 for(const k of fields){const x=$(k);if(x.type==="checkbox")x.checked=!!c[k];else x.value=k==="levels"?c.levels.join(", "):c[k]}
 $("frame8").value=c.frame8||"plain";$("housing").value=c.housing||"legacy";hardwareNote();
 $("jointChoice").hidden=families[c.type].form!=="angle";$("nodeKit").value=c.nodeKit||"legacy";
 $("preset").value=presets.some(v=>v.id===c.id)?c.id:"custom";
 const mono=c.type==="M1";
 $("baseLabel").textContent=mono?"底部直径":"塔脚边长";$("neckLabel").textContent=mono?"顶部直径":"塔头边长";
 $("sector").max=mono?4:families[c.type].n;
 $("mount").disabled=mono;
 $("refined").disabled=mono;
 $("faceTop").disabled=mono;
 $("originNote").textContent=families[c.type].source+(c.detail?"。附加背鳍与侧挂细节。":"。");
 M.dirty=false;$("formNote").textContent="";$("formNote").className="note";
}
function collect(){
 let c=JSON.parse(JSON.stringify(M.sample));
 for(const k of fields){
  const e=$(k);
  if(e.type==="checkbox")c[k]=k==="dish"?Number(e.checked):e.checked;
  else if(k==="levels"){
     const xs=e.value.trim().split(/[,，、;；\s]+/).map(Number);
     if(!xs.length||xs.some(q=>!Number.isFinite(q)))throw Error("请按米填写每层中心挂高");
     c[k]=xs;
  }else if(["type","mount","housing","nodeKit","frame8"].includes(k))c[k]=e.value;
  else{if(!e.value.trim())throw Error("缺少参数 "+k);c[k]=Number(e.value)}
 }
 if(c.frame8==="plain")delete c.frame8;
 if(!c.detail||c.housing==="legacy")delete c.housing;
 if(!c.detail||!c.sparse)delete c.sparse;
 if(families[c.type].form!=="angle"||c.nodeKit==="legacy")delete c.nodeKit;
 if(families[c.type].n===1){c.mount="post";c.faceTop=false;c.refined=false}
 if(M.dirty){c.id="Edit-"+c.type+"-"+c.seed;c.title="自定义 · "+families[c.type].name}
 return A.config(c);
}
function warnings(ex,rejected=null){
 M.reject=rejected;
 const n=$("formNote");n.className="note error";n.textContent=String(ex.message||ex)+"。画面和导出仍对应上次通过检查的模型。";
 if(!rejected?.errors?.length)return;
 const b=document.createElement("button");b.className="text-btn";b.id="rejections";b.textContent="查看 "+rejected.errors.length+" 条问题 ↗";
 b.onclick=()=>{
    open("本次生成未通过 · "+rejected.id,'<p>以下位置为构件包围盒中心，单位米。保留每条问题的判据和关联构件。</p>'+
      rejected.errors.slice(0,30).map(r=>'<h3>'+esc(r.rule)+'　'+esc(r.id)+'</h3><p>'+esc(r.label)+'</p>'+
       signal("位置",esc(r.position.map(x=>num(x,3)).join(" / ")))+signal("关联",esc(r.related||"—"))+
       signal("实测",esc(r.measured))+signal("判据",esc(r.limit))+'<p>'+esc(r.action)+'</p>').join("")+
      (rejected.errors.length>30?"<p>仅列出前 30 条，完整记录可下载。</p>":"")+
      '<button class="solid" id="saveRejection">下载本次检查记录 ↓</button>');
    $("saveRejection").onclick=()=>download(rejected.id+"_rejected.json",JSON.stringify(rejected,null,2),"application/json")
 };n.appendChild(b)
}
function changed(){
 M.dirty=true;$("formNote").className="note dirty";$("formNote").textContent="有待应用的参数，结果仍对应已生成的模型。";
}
for(const k of fields)$(k).addEventListener("input",changed);
$("type").onchange=()=>{
 let id=Object.keys(families).includes($("type").value)?$("type").value:"A3";
 const base=presets.find(t=>t.type===id);fill(base);changed();$("preset").value="custom"
};
$("H").onchange=()=>{
 const v=Number($("H").value);if(!(v>=20&&v<=64))return;
 const prev=M.sample,entry=prev.levels.join(", ");
 if($("levels").value===entry){
   const dz=v-prev.H;let shifted=prev.levels.map(h=>A.round(h+dz,2));
   if(shifted[0]<8)shifted=A.sampleConfig(prev.type,v,v*.79,Math.min(prev.levels.length,3),prev.seed).levels;
   $("levels").value=shifted.join(", ")
 }
 if(Number($("bays").value)===prev.bays)$("bays").value=A.clamp(Math.round(prev.bays*v/prev.H),prev.type==="M1"?3:6,prev.type==="M1"?10:34);
 changed()
};
function setScene(c,options={}){
 let candidate;
 try{
   candidate=A.generate(c);
   if(!candidate.audit.pass){
      const item=candidate.audit.errors[0];
      warnings(Error(item.rule+" · "+item.id+" · "+item.label+"，"+item.action),candidate.audit);return false;
   }
 }catch(e){warnings(e);return false}
 M.reject=null;M.y=candidate;M.ring=0;M.station=0;M.exposure=0;
 fill(candidate.scene.config);
 if(!options.retain){
   M.prior={H:c.H,h:2*Math.round(M.y.scene.nominalCenter/2)};
   M.replica=null;M.drawSeed=c.seed+928341;M.probes=512;M.metric="macro";M.side="shell24";
   M.pose={start:25,offset:.6,bearing:65,pitchErr:0,delta:0,gap:3};
   M.preview=true;
 }
 $("pH").value=M.prior.H;$("ph").value=M.prior.h;
 $("criterion").value=M.metric;$("boxMethod").value=M.side;
 $("drawSeed").value=M.drawSeed;$("probes").value=M.probes;$("budget").value=M.budget;
 $("replayNote").hidden=!M.replica;$("replayNote").textContent=M.replica?"载入源　"+M.replica+"。下方结果按当前设置重算。":"";
 $("subtitle").textContent=c.id+"　/　"+candidate.scene.parts.length+" 构件　·　"+candidate.audit.triangles.toLocaleString("en-US")+" 三角面";
 $("sceneName").textContent=c.title;
 $("auditBadge").textContent="结构校验通过 ↗";
 view.setModel(candidate.scene,candidate.m);
 M.view="all";press("views","all");M.mode=0;press("modes",0);
 if(!options.retain){M.choice="fixed";M.fixed="C8U";$("guard").checked=false}
 $("showCam").checked=M.preview;$("cornerCam").hidden=!M.preview;
 configureCounts();updateRoute(true);legend();view.resize();
 return true
}
function loadPreset(id){
 const cfg=presets.find(p=>p.id===id);
 if(!cfg)return;
 M.n=20;M.budget=512;$("budget").value="512";setScene(cfg);
 if($("right").scrollTo)$("right").scrollTo(0,0);
}
$("preset").innerHTML=presets.map(v=>opt(v.id,v.id+"　"+v.title)).join("")+opt("custom","自定义参数");
$("preset").onchange=e=>{if(e.target.value!=="custom")loadPreset(e.target.value)};
$("type").innerHTML=Object.entries(families).map(([k,a])=>opt(k,a.name)).join("");
$("restore").onclick=()=>loadPreset(presets.some(p=>p.id===M.sample.id)?M.sample.id:presets.find(t=>t.type===M.sample.type).id);
$("assemble").onclick=()=>{try{if(setScene(collect())){notify("已重新生成并校验，正在复算");if(innerWidth<=720)window.scrollTo(0,0)}}catch(e){warnings(e)}};
$("variation").onclick=()=>{
 try{
  let old=collect();const seed=1+Math.floor(Math.random()*2147483600);
  const c=A.sampleConfig(old.type,old.H,(old.levels[0]+old.levels.at(-1))*.5,old.levels.length,seed,old.density,old.cabs);
  c.title="变体 · "+families[c.type].name;c.detail=old.detail;
  if(old.detail&&old.housing)c.housing=old.housing;if(old.detail&&old.sparse)c.sparse=true;
  if(old.nodeKit)c.nodeKit=old.nodeKit;
  if(setScene(c)&&innerWidth<=720)window.scrollTo(0,0);
 }catch(e){warnings(e)}
};
function fixedRule(rule){
 if(!rule)throw Error("未找到规则");
 return A.scheduled(rule,A.observation(M.actual.T,rule.mode==="K"?M.prior:null))
}
function planFor(kind){
 if(kind==="fixed")return fixedRule(ruleById(M.fixed));
 let rule;
 if(kind==="K"&&M.n===20&&$("guard").checked)return A.guard(rules.find(p=>p.id==="U20"),rules.find(p=>p.id==="K20"),A.observation(M.actual.T,M.prior));
 if(kind==="custom")rule={id:"MANUAL",mode:"U",n:M.n,custom:M.custom};
 else if(kind==="D20")rule=rules.find(r=>r.id==="D20");
 else rule=rules.find(x=>x.id===kind+M.n);
 if(!rule)throw Error("未找到此站数的冻结规则");
 return A.makePlan(rule,M.actual,M.prior.H,M.prior.h)
}
$("recipe").innerHTML=opt("","基础规则或自定义")+recipeList.filter(q=>!["U20","K20","D20","U18","K18"].includes(q.id)&&!q.id.endsWith("_switch")).map(q=>opt(q.id,(DB.names[q.id]||q.id)+((DB.names[q.id]||"").includes("已知")||(DB.names[q.id]||"").includes("通用")?"":"　"+(q.mode==="K"?"已知":"通用")))).join("");
$("recipe").onchange=()=>{
  const id=$("recipe").value;
  if(id){M.fixed=id;M.choice="fixed"}else{M.choice="U";M.n=20}
  $("guard").checked=false;configureCounts();updateRoute(true)
};
function configureCounts(){
 const customOption=$("recipe").querySelector("option[value='CUSTOM7']");
 if(M.local7&&!customOption)$("recipe").insertAdjacentHTML("beforeend",opt("CUSTOM7","我的分圈设计"));
 if(!M.local7&&customOption)customOption.remove();
 $("recipe").value=M.choice==="fixed"?M.fixed:"";
 if(M.choice==="fixed"){
    const q=ruleById(M.fixed);if(!q)throw Error("方案不在冻结目录");
    M.n=(q.alt&&M.actual?.T>=q.trigger?q.alt[0].n:q.rings7?.[0].n)||q.n||q.a?.[0]||36;
    $("count").innerHTML=opt(M.n,(q.a||q.rings7)?"按圈分配":M.n+" 站");
    $("count").disabled=true;$("priorPanel").hidden=q.mode!=="K";$("guardBox").hidden=true;
    press("policies","");
    $("policyNote").textContent=(q.mode==="K"?"只用 T、H 与一个粗略挂高 h。":"只用标心读数 T。")+(q.id==="A"?"原始四圈按原有顺序，每圈 36 站。":q.manual?"自定义几何已固定为当前高度偏移，仍按每圈等角停拍。":q.rings7?"等角停稳，箭头为实际首站至末站。":q.a?"各圈等角，站数按统一规则分配。":"各圈等角，停稳后曝光。");
    $("custom").hidden=true;$("turnRows").hidden=false;return
 }
 const n=M.choice==="custom"?Array.from({length:29},(_,j)=>j+12):M.choice==="D20"?[20]:M.choice==="K"?[18,20,22]:[18,20];
 if(!n.includes(M.n))M.n=20;
 $("count").innerHTML=n.map(j=>opt(j,j+" 站")).join("");$("count").value=M.n;
 $("priorPanel").hidden=M.choice!=="K";$("guardBox").hidden=M.choice!=="K"||M.n!==20;
 $("count").disabled=M.choice==="D20";press("policies",M.choice);
 $("policyNote").textContent=({U:"通用航线只读标心高度 T。设备和塔高对规划器隐藏。",K:"只额外输入钢顶 H 和一个大概挂高 h。默认用主板层上下界的中点取整至 2 米，可改成现场估计。",D20:"沿用 R4 四圈基准，底圈相对起飞点定高。",custom:"四圈等角停稳。前三圈的高度填相对标心点的偏移，第四圈填相对起飞点高度。双拍可留空。"})[M.choice];
 $("custom").hidden=M.choice!=="custom";$("turnRows").hidden=M.choice==="custom";
 if(M.choice==="custom"){
   $("custom").innerHTML='<table><thead><tr><th>圈</th><th>半径</th><th>高度</th><th>俯仰</th><th>再拍</th></tr></thead><tbody>'+
     M.custom.map((row,i)=>'<tr><td>'+(i+1)+'</td>'+row.map((z,j)=>'<td><input type="number" aria-label="第 '+(i+1)+' 圈 '+["半径","高度","俯仰","再拍"][j]+'" value="'+(z??"")+'" step=".5" data-r="'+i+'" data-c="'+j+'"></td>').join("")+'</tr>').join("")+'</tbody></table>';
 }
}
function progress(n,txt){
 $("progressFill").style.width=clampnum(n)*100+"%";$("runState").textContent=txt;
}
function clampnum(x){return Math.min(1,Math.max(0,x))}
function clearResults(){
 M.busy=false;
 M.answer=null;M.draw=null;M.comparison=null;view.results(null,null);
 $("statusBadge").textContent="待计算";$("statusBadge").className="";$("rates").innerHTML="";$("slices").innerHTML="";$("authView").innerHTML="";$("inplace").innerHTML="";$("boxAudit").innerHTML="";$("compareScore").disabled=false;
 $("explain").textContent="重新计算完整几何，未显示的构件仍参与遮挡。";$("compareBtn").disabled=false;
 $("runState").className="note";progress(0,"")
}
function updateRoute(auto=true){
 try{
   version++;clearTimeout(lastWorker);
   M.actual=A.scenario(M.y.scene,M.pose);
   M.route=planFor(M.choice);
   $("compareBtn").textContent="同场对照 MixU、R7U、C8U、C8K 与当前方案";
   const e=A.cost(M.route);
   $("markInfo").textContent="标心 T = "+num(M.actual.T,2)+" m　·　起飞点高差 "+(M.pose.delta>0?"+":"")+M.pose.delta+" m"+(M.route.mix===undefined?"":"　·　K 权重 "+pc(100*M.route.mix));
   $("turnRows").innerHTML=G.orbitEditor.table7(M.route);
   const upper=A.cost(fixedRule(ruleById("MixU")));
   const benefit=upper.max-e.max;
   $("comparePower").textContent="与 MixU 同口径相比，耗电上端"+(Math.abs(benefit)<.005?"相同。":((benefit>=0?"少":"多")+num(Math.abs(benefit),2)+" 个百分点。"));
   $("flightPattern").textContent=(M.route.useHigh?"高标心分支 · ":"")+M.route.rings.map((q,i)=>A.ringLength(M.route,i)).join(" / ")+" 站　·　"+(e.photos-e.stops)+" 次同点加拍";
   $("flightCounts").textContent=e.stops+" 次停稳　·　"+e.photos+" 张　·　"+num(e.L)+" 米";
   $("cost").textContent=pc(e.min)+" – "+pc(e.max);
   $("warning").textContent=M.route.order?"":"末圈与上圈高度顺序或间隔不满足实验约束，判为不适用。";
   $("run").disabled=false;
   M.mode=0;press("modes",0);clearResults();
   M.ring=Math.min(M.ring,M.route.rings.length-1);
   M.station=Math.min(M.station,A.ringLength(M.route,M.ring)-1);
   chip("ringButtons",M.route.rings.map((r,i)=>[i,i===M.route.rings.length-1?"末圈":(i+1)+" 圈"]),M.ring,x=>setStop(+x,M.station));
   view.setRoute(M.route,M.actual);
   setStop(M.ring,M.station,M.exposure);legend();
   if(auto&&M.tab==="work")lastWorker=setTimeout(()=>calculate(false),130)
 }catch(e){
   $("warning").textContent=e.message;clearResults();$("run").disabled=true;$("compareBtn").disabled=true;$("compareScore").disabled=true;
   $("turnRows").innerHTML="";$("comparePower").textContent="";$("flightPattern").textContent="";$("cost").textContent="待修正";$("flightCounts").textContent="暂留上次有效机位示意";M.route=null;
 }
}
function customRead(){
 const x=M.custom.map(r=>r.slice());
 for(const v of $("custom").querySelectorAll("input")){
   const i=+v.dataset.r,j=+v.dataset.c;
   x[i][j]=!v.value.trim()?(j===3?null:NaN):v.valueAsNumber
 }
 M.custom=x;updateRoute(false)
}
$("custom").onchange=customRead;
chip("policies",[["U","通用 U"],["K","已知 K"],["D20","D20"],["custom","自定义"]],"U",k=>{
 if(k===M.choice)return;
 M.choice=k;configureCounts();updateRoute(true)
});
$("count").onchange=()=>{M.n=+$("count").value;configureCounts();updateRoute(true)};
$("guard").onchange=()=>updateRoute(true);
$("criterion").onchange=()=>{M.metric=$("criterion").value;updateRoute(true)};
$("boxMethod").onchange=()=>{M.side=$("boxMethod").value;updateRoute(true)};
$("budget").onchange=()=>{M.budget=+$("budget").value;updateRoute(true)};
$("probes").onchange=()=>{M.probes=+$("probes").value;updateRoute(true)};
$("drawSeed").onchange=()=>{const v=$("drawSeed").valueAsNumber;if(!Number.isInteger(v)||v<1||v>4294967295){$("drawSeed").value=M.drawSeed;notify("表面采样种子应是 1 至 4294967295 的整数");return}M.drawSeed=v;updateRoute(true)};
for(const k of ["pH","ph"])$(k).onchange=()=>{
 M.prior={H:$("pH").valueAsNumber,h:$("ph").valueAsNumber};updateRoute(true)
};
$("turnRows").onclick=e=>{const b=e.target.closest(".turn");if(b)setStop(+b.dataset.ring,M.station)};
$("poseBtn").onclick=()=>{
 const types=[["gap","标心点高出塔尖 / m",.2,8],["delta","起飞点相对塔基 / m",-4,4],["offset","水平标心误差 / m",0,2.5],["bearing","偏移方向 / °",-360,360],["start","起始方位 / °",-360,360],["pitchErr","俯仰偏差 / °",-3,3]];
 open("仿真环境与标心误差",'<p>本面板用于构造测试环境。规划器只读换算后的 T，已知分支另读 H 和 h。偏移方向和起始角均由本地 +X 逆时针计。</p>'+types.map(([k,l,lo,hi])=>'<label>'+l+'　('+lo+' 至 '+hi+')<input id="pose_'+k+'" type="number" min="'+lo+'" max="'+hi+'" step=".1" value="'+M.pose[k]+'"></label>').join("")+'<div class="note" id="issue"></div><div class="row"><button id="poseDefault" class="ghost">恢复默认</button><button id="poseOK" class="solid">应用并复算</button></div>');
 $("poseDefault").onclick=()=>types.forEach(([k],i)=>$("pose_"+k).value=[3,0,.6,65,25,0][i]);
 $("poseOK").onclick=()=>{
   const temp={};
   for(const [k,l,lo,hi] of types){const a=$("pose_"+k).valueAsNumber;if(!(a>=lo&&a<=hi)){$("issue").textContent="请检查 "+l;return}temp[k]=a}
   M.pose=temp;close();updateRoute(true)
 }
};
function setStop(j,k,b=0){
 if(!V.bundle)return;
 const route=V.route;
 M.ring=A.clamp(j,0,route.rings.length-1);const count=A.ringLength(route,M.ring);M.station=A.clamp(k,0,count-1);
 const t=V.bundle.stops[A.ringStart(route,M.ring)+M.station];
 M.exposure=A.clamp(b,0,t.photos.length-1);M.frame=t.photos[M.exposure];
 const f=V.bundle.frames[M.frame];
 $("station").max=count;$("station").value=M.station+1;$("indexInfo").textContent=(M.station+1)+" / "+count;
 $("frameInfo").textContent="塔基上方 "+num(f.center[2])+" m　·　半径 "+num(f.radius,2)+" m　·　"+A.round(f.pitch,1)+"°";
 press("ringButtons",M.ring);
 chip("shotButtons",t.photos.map((z,i)=>[i,A.round(V.bundle.frames[z].pitch,1)+"°"]),M.exposure,q=>setStop(M.ring,M.station,+q));
 G.orbitEditor.roll(route,V.bundle,M.ring,M.station,setStop);
 for(let a of $("turnRows").querySelectorAll(".turn"))a.classList.toggle("active",+a.dataset.ring===M.ring);
 view.setFrame(M.frame)
}
chip("ringButtons",[[0,"第一圈"],[1,"第二圈"],[2,"第三圈"],[3,"底圈"]],0,x=>setStop(+x,M.station));
$("station").oninput=()=>setStop(M.ring,+$("station").value-1,M.exposure);
$("prev").onclick=()=>setStop(M.ring,(M.station+A.ringLength(V.route,M.ring)-1)%A.ringLength(V.route,M.ring),M.exposure);
$("next").onclick=()=>setStop(M.ring,(M.station+1)%A.ringLength(V.route,M.ring),M.exposure);
function stageControls(){
 chip("views",[["all","全站"],["head","塔顶"],["base","塔下"],["top","俯视"]],"all",key=>{
   V.sel=-1;V.mask=-1;view.focus(key);press("views",key);legend()
 });
 chip("modes",[[0,"构件"],[1,"覆盖"],[2,"缺口"]],0,k=>{
   if(+k&&!M.answer){notify("等待本次七区评价完成");if(!M.busy&&M.route)calculate(false);return}
   M.mode=+k;V.mode=+k;V.mask=-1;V.sel=-1;press("modes",k);legend();view.ask()
 });
 $("drawRoute").onchange=view.ask;
 $("showCam").onchange=()=>{M.preview=$("showCam").checked;$("cornerCam").hidden=!M.preview;view.resize()};
 $("resetView").onclick=()=>{V.sel=-1;V.mask=-1;view.focus("all",true);press("views","all");legend()};
 $("spins").onclick=()=>{V.active=!V.active;$("spins").classList.toggle("on",V.active);view.ask()};
 $("expand").onclick=()=>{$("work").classList.toggle("solo");view.resize()};
 $("pov").onclick=$("largeCam").onclick=()=>{$("cornerCam").classList.toggle("large");view.resize()};
 document.addEventListener("keydown",e=>{if(e.key==="Escape"&&!$("modal").open){$("cornerCam").classList.remove("large");$("work").classList.remove("solo");view.resize()}})
}
function legend(){
 $("legend").innerHTML=M.mode?
    '<span class="key"><i style="background:#45dbaf"></i>细节合格</span><span class="key"><i style="background:#f1cd55"></i>仅几何</span><span class="key"><i style="background:#eb9553"></i>视角不足</span><span class="key"><i style="background:#fb7967"></i>无观测</span>':
    tags.map((v,j)=>'<button data-zone="'+j+'" class="'+(V.mask>=0&&V.mask!==j?"off":"")+'"><i style="background:'+A.palette[j]+'"></i>'+v+'</button>').join("");
 if(V.mask>=0)$("legend").innerHTML+='<button data-zone="-1">全部显示</button>';
 $("legend").innerHTML+='<button id="browseParts">构件清单 ↗</button>';
 $("browseParts").onclick=inventory;
}
$("legend").onclick=e=>{const b=e.target.closest("[data-zone]");if(b)filterZone(+b.dataset.zone)};
function filterZone(z){V.mask=V.mask===z?-1:z;V.sel=-1;view.ask();legend()}
function component(i){
 const p=M.y.scene.parts[i];if(!p)return;
 V.sel=i;V.mask=-1;V.mode=M.mode=0;press("modes",0);legend();view.ask();
 const a=M.answer?.part[i];
 const list=Array.from(new Set(p.links.map(l=>l.host)));
 let body='<div class="cap">'+esc(p.id)+'　/　'+A.labels[p.zone]+'</div>'+signal("IFC 类别",p.ifc)+signal("包围盒中心 · m",p.position.map(z=>num(z,3)).join(" / "))+signal("世界包围盒 · m",p.dimensions.map(z=>num(z,3)).join(" × "));
 if(p.hang)body+=signal("中心挂高",num(p.hang,3)+" m");
 if(p.surfaceVariant)body+=signal("散热结构",esc(A.housings[p.surfaceVariant].name))+signal("片数",p.finCount);
 if(p.tilt!==undefined)body+=signal("机械下倾",num(p.tilt,2)+"°");
 if(a)body+=signal("外部点 / 几何合格 / 细节合格",a.n+" / "+a.g+" / "+a.d);
 body+='<p>'+esc(p.note)+'</p><h3>支承或连接对象</h3>';
 body+=list.map(k=>'<button class="unit-button" data-goto="'+esc(k)+'">'+esc(k)+'<span>'+esc(M.y.scene.parts.find(z=>z.id===k).label)+' ↗</span></button>').join("")||'<p>场地根节点</p>';
 body+='<div class="row"><button class="ghost" id="allParts">清单</button><button class="solid" id="focusPart">聚焦这个构件</button></div>';
 open(p.label,body);
 $("focusPart").onclick=()=>{close();view.focus("object");press("views","")};
 $("allParts").onclick=inventory;
}
function inventory(){
 const p=M.y.scene.parts;
 open("构件清单 · "+p.length,'<input id="searchPart" placeholder="编号、部位或构件名称" aria-label="检索构件"><div class="unit-selection" id="partList"></div>');
 const show=()=>{
  const s=$("searchPart").value.trim().toLowerCase();
  $("partList").innerHTML=p.filter(q=>(q.id+" "+q.label+" "+A.labels[q.zone]).toLowerCase().includes(s)).map(q=>'<button class="unit-button" data-goto="'+esc(q.id)+'"><span>'+esc(q.id)+'</span><span>'+q.label+' ↗</span></button>').join("")||"<p>没有匹配的构件。</p>"
 };
 $("searchPart").oninput=show;show()
}
$("dialogBody").onclick=e=>{const b=e.target.closest("[data-goto]");if(b)component(M.y.scene.parts.findIndex(q=>q.id===b.dataset.goto))};
function output(){
 const a=M.answer;if(!a)return;
 const ok=a.complete,bad=a.groups.filter(k=>!k.pass).length;
 $("statusBadge").textContent=ok?"七区通过":bad?bad+" 区不足":(!a.route.order?"圈次无效":a.graph.groups!==1?"共视断开":"塔身缺段");
 $("statusBadge").className=ok?"ok":"error";
 $("rates").innerHTML='<div class="rate head"><span>分区</span><span>G3</span><span>D3</span><span>通过</span></div>'+a.groups.map((q,i)=>
    '<button class="rate row-button" data-block="'+i+'"><span class="key"><i style="background:'+A.palette[i]+'"></i>'+tags[i]+'</span><span class="'+(q.Gpct<80?"miss":"")+'">'+pc(q.Gpct)+'</span><span class="'+(q.Dpct<60?"miss":"")+'">'+pc(q.Dpct)+'</span><span class="'+(q.pass?"ok":"miss")+'">'+(q.pass?'✓':'未过')+'</span></button>').join("");
 const n=a.bands.filter(t=>t.d>0).length;
 $("slices").innerHTML='<div class="small-lab"><b>塔身八段 · D3%</b><span>'+n+' / 8 段有支持</span></div><div class="bands">'+a.bands.map((v,i)=>{
   const x=100*v.d/Math.max(v.n,1),active=(x>=60);
   return '<button data-seg="'+i+'" style="background:'+(active?"#d8f0e7":x>0?"#fae7ce":"#f9d1c6")+';color:'+(active?"#13574b":"#8b4018")+'" title="'+v.d+'/'+v.n+'">'+(v.n?Math.round(x):"—")+'</button>'
 }).join("")+'</div><div class="small-lab"><span>塔脚</span><span>钢顶</span></div><div id="sectionInfo" class="note">点选高度段核对局部视角。</div>';
 $("authView").innerHTML=signal("照片共视图",a.graph.groups===1?"全部连通":a.graph.groups+" 个分量")+signal("外部目标样点",a.groups.reduce((acc,q)=>acc+q.outer,0).toLocaleString("en-US"))+signal("八段加严检查",a.strict?"通过":"未过");
 $("explain").textContent="逐区要求 G3 ≥ 80%、D3 ≥ 60%，同时检查共视连通、圈序与塔身空段。加严时各段须至少 8 个外露点、D3 ≥ 60%，且每台板件和箱体六边均有支撑。";
 const ex=a.extent;
 $("boxAudit").innerHTML=signal("评价口径",metricName[a.metric])+signal("设备六边均有支撑",ex.pass+" / "+ex.total+" 台")+
     signal("含设备边界的严格判定",a.rigorous?"通过":"未过")+signal("已识别散热阵列",a.banks.length+" 组")+
     '<button class="text-btn" id="showBoxes">逐台核查长、宽、厚 ↗</button>';
 $("showBoxes").onclick=()=>showDetails(ex);
}
function showDetails(ex){
 const rows=ex.rows.slice().sort((a,b)=>a.count-b.count||a.key.localeCompare(b.key));
 const td=t=>'<td class="'+(t.ok?'ok':'miss')+'" title="合格点 / 候选点">'+t.seen+'/'+t.n+'</td>';
 open("板件和箱体的六个边界",'<p>沿设备自身三条轴，在两端各取 20 mm 范围。表内为 D3 合格点 / 候选点。每端须有至少两点相距 20 mm 以上。点编号可查看实体。此检验不等于量测精度。</p><div class="scroll"><table><thead><tr><th>资产</th><th>通过</th><th colspan="2">短轴</th><th colspan="2">中轴</th><th colspan="2">长轴</th></tr></thead><tbody>'+
 rows.map(q=>'<tr><td><button class="text-btn" data-goto="'+esc(q.key)+'">'+esc(q.key)+'</button></td><td>'+q.count+'/6</td>'+q.res.map(td).join("")+'</tr>').join("")+'</tbody></table></div>');
}
$("rates").onclick=e=>{const b=e.target.closest("[data-block]");if(!b)return;
 const k=+b.dataset.block;filterZone(k);const g=M.answer.groups[k];
 $("sectionInfo").textContent=A.labels[k]+(g.area!==undefined?"，外露 "+num(g.area,2)+" ㎡":"")+"，外部点 "+g.outer+"，三机位可见 "+g.three+"，几何合格 "+g.G+"，细节合格 "+g.D+"。"
};
$("slices").onclick=e=>{const b=e.target.closest("[data-seg]");if(!b)return;
 const i=+b.dataset.seg,q=M.answer.bands[i],h=M.y.scene.steel;
 $("sectionInfo").textContent=num(i*h/8)+" 至 "+num((i+1)*h/8)+" 米，外部点 "+q.n+"，几何合格 "+q.g+"，细节合格 "+q.d+"。";
 V.mask=-1;V.sel=-1;view.focus("band",false,i);press("views","");legend();
};
function applyReply(msg){
 if(msg.version!==version)return;
 if(msg.error){M.busy=false;$("run").disabled=false;progress(0,msg.error);$("runState").className="note error";return}
 if(!msg.out){progress(msg.value,msg.stage);return}
 M.draw=msg.draw;M.answer=msg.out[0];M.busy=false;$("run").disabled=false;
 view.results(M.draw,M.answer);output();
 progress(1,"已完成 · "+M.answer.route.id+"　"+M.budget+" 点/区　"+num((performance.now()-M.started)/1000,1)+" 秒");
 if(msg.out.length>1){
   M.comparison=msg.out.slice(1);
   if(msg.byTarget){
     $("inplace").innerHTML='<table><thead><tr><th>同一航线</th><th>设备 G3</th><th>塔身 G3</th><th>七区</th></tr></thead><tbody>'+M.comparison.map(y=>'<tr><td>'+metricName[y.metric]+'</td><td>'+pc(y.groups[3].Gpct)+'</td><td>'+pc(y.groups[2].Gpct)+'</td><td>'+(y.complete?"通过":"未过")+'</td></tr>').join("")+'</tbody></table><p class="note">不改航线和遮挡体。三种方法各自定义分母，设备边界另外核对。</p>'
   }else{
     $("inplace").innerHTML='<table><thead><tr><th>同场</th><th>设备 G3</th><th>严格通过</th><th>耗电上端</th></tr></thead><tbody>'+M.comparison.map(y=>'<tr><td>'+y.route.id+'</td><td>'+pc(y.groups[3].Gpct)+'</td><td>'+(y.rigorous?"通过":"未过")+'</td><td>'+pc(y.energy.max)+'</td></tr>').join("")+'</tbody></table><p class="note">当前口径下，同一 BIM、误差和表面样本。K 输入 H = '+num(M.prior.H)+' m，h = '+num(M.prior.h)+' m。</p>'
   }
 }
}
function calculate(compare=false,compareMetric=false){
 if(!M.route)return;
 clearTimeout(lastWorker);const routes=[M.route];
 if(compare){
   try{
     for(const id of ["MixU","R7U","C8U","C8K"])routes.push(fixedRule(ruleById(id)));
     if(!["MixU","R7U","C8U","C8K"].includes(M.route.id))routes.push(M.route);
   }
   catch(e){notify(e.message);return}
 }
 const seed=M.drawSeed;
 const request={version:++version,config:M.y.scene.config,seed,probes:M.probes,budget:M.budget,pose:M.actual,routes,metric:M.metric,side:M.side,compareMetric};
 M.started=performance.now();M.busy=true;$("run").disabled=true;progress(.01,"准备独立表面样点");
 if(worker&&M.pending){worker.terminate();worker=null;M.pending=false}
 const viaCPU=()=>{
  try{
   A.calculation(request,null,applyReply);
  }catch(err){applyReply({version:request.version,error:String(err)})}
 };
 try{
    if(!workerURL)workerURL=URL.createObjectURL(new Blob([$("kernel").textContent,"\n",$("worker").textContent],{type:"text/javascript"}));
    if(!worker)worker=new Worker(workerURL);
    worker.onmessage=e=>{if(e.data.out||e.data.error)M.pending=false;applyReply(e.data)};
    worker.onerror=e=>{e.preventDefault();M.pending=false;worker.terminate();worker=null;if(request.version===version)viaCPU()};
    M.pending=true;worker.postMessage(request)
 }catch(e){M.pending=false;viaCPU()}
}
$("run").onclick=()=>calculate(false);$("compareBtn").onclick=()=>calculate(true);$("compareScore").onclick=()=>calculate(false,true);
function session(){
 return {version:"TowerOrbit-R8",local7:M.fixed==="CUSTOM7"?M.local7:null,metric:M.metric,side:M.side,fixed:M.fixed,config:M.y.scene.config,pose:M.pose,known:M.prior,n:M.n,mode:M.choice,custom:M.custom,budget:M.budget,drawSeed:M.drawSeed,probes:M.probes,replica:M.replica,guard:$("guard").checked}
}
function saveMenu(){
 const s=M.y.scene;
 open("导出当前场景",'<p>输出仅包含已生成并通过结构检查的模型。按米保存，无材质贴图。若修改参数后尚未生成，输出仍对应当前画面。</p>'+[
    ["state","可重载的实验参数","几何种子、先验、标心误差和航线","JSON"],["ifc","IFC4 构件模型","带编号、类别、属性与支承关系","IFC"],
    ["glb","三维网格","每件独立节点，语义分色","GLB"],["semantic","结构化场景","构件坐标、几何、依据与连接锚点","JSON"],
    ["camera","整组虚拟相机","每次曝光的标定内参、光心与外参，非飞控文件","JSON"],
    ["preview","当前虚拟取景","5280 × 3956 构件分色图，浏览器栅格近似","PNG"],
    ["report","校验与评估快照","七区、塔身八段、假设、仿真路线","JSON"],["table","构件观测统计","有效分母、几何和细节合格点数","CSV"]].map(([id,txt,sub,fmt])=>'<button class="file-row" data-export="'+id+'"><span><b>'+txt+'</b><small>'+sub+'</small></span><em>'+fmt+' ↓</em></button>').join(""));
 $("dialogBody").querySelectorAll("[data-export]").forEach(b=>b.onclick=()=>{
   const what=b.dataset.export,a=M.answer;
   if(!a&&["report","table"].includes(what)){close();notify("请先运行评价");return}
   if(["preview","camera","state"].includes(what)&&!M.route){close();notify("请先修正航线参数");return}
   if(what==="camera")download(s.id+"_cameras.json",JSON.stringify(A.cameras(s,M.route,M.actual),null,2),"application/json");
   else if(what==="preview"){
     const f=V.bundle.frames[M.frame],b=f.basis,pov=$("pov");
     const name=s.id+"_"+M.route.id+"_P"+A.index(M.frame+1,3)+".png";
     try{
       pov.width=5280;pov.height=3956;
       view.preview.draw({w:1,h:1,m:[b.slice(0,3),b.slice(3,6),b.slice(6,9)],ppm:1,mask:-1,sel:-1,mode:0,origin:f.center});
       pov.toBlob(buf=>{if(!buf){notify("当前浏览器无法导出此尺寸，请用工程离线渲染脚本");return}download(name,buf,"image/png")},"image/png");
     }catch(ex){notify(ex.message)}
     finally{view.updateCam()}
   }
   else if(what==="ifc")download(s.id+".ifc",A.ifc(s,M.y.m),"application/x-step");
   else if(what==="glb")download(s.id+".glb",A.glb(s,M.y.m),"model/gltf-binary");
   else if(what==="table")download(s.id+"_parts.csv","\ufeffID,分区,类别,外部样点,几何合格,细节合格\n"+s.parts.map((p,i)=>[p.id,A.labels[p.zone],p.label,a.part[i].n,a.part[i].g,a.part[i].d].join(",")).join("\n"),"text/csv;charset=utf-8");
   else{
     const obj=what==="state"?session():what==="semantic"?A.structured(s):
        {input:session(),physics:"geometric only, not a flight control file",rules:M.y.audit,
         route:M.route,energy:a.energy,metric:a.metric,extent:a.extent,banks:a.banks,rigorous:a.rigorous,coverage:a.groups,bands:a.bands,graph:a.graph,complete:a.complete,strict:a.strict,
         comparison:(M.comparison||[]).map(x=>({route:x.route,metric:x.metric,coverage:x.groups,energy:x.energy,complete:x.complete,strict:x.strict,rigorous:x.rigorous})),
         draw:{per_zone:M.budget,seed:M.drawSeed,probes:M.probes}};
     download(s.id+"_"+what+".json",JSON.stringify(obj,null,2),"application/json")
   }
 });
}
$("save").onclick=()=>M.tab==="experiment"?G.saveResults():saveMenu();$("openFile").onclick=()=>$("file").click();
$("file").onchange=async()=>{
 const f=$("file").files[0];if(!f)return;$("file").value="";
 try{
   if(f.size>8e6)throw Error("请导入体积较小的实验参数 JSON");
   const o=JSON.parse(await f.text());
   const c=o.config||o.generation||o;
   if(!c||typeof c!=="object")throw Error("参数无效");
   const cfg=Object.fromEntries(["id","title",...fields].filter(k=>Object.hasOwn(c,k)).map(k=>[k,c[k]]));
   A.config(cfg);
   if(["TowerOrbit-R5","TowerOrbit-R6","TowerOrbit-R7","TowerOrbit-R8"].includes(o.version)){
      const v=o.pose;if(!v||[["gap",.2,8],["delta",-4,4],["offset",0,2.5],["bearing",-360,360],["start",-360,360],["pitchErr",-3,3]].some(([k,a,b])=>!Number.isFinite(v[k])||v[k]<a||v[k]>b))throw Error("标心参数无效");
      if(!Number.isInteger(o.n)||!["U","K","custom","D20","fixed"].includes(o.mode)||![192,512,768,1024,2048].includes(o.budget))throw Error("采样配置无效");
      if(![512,2048].includes(o.probes??512)||!Number.isInteger(o.drawSeed??c.seed+928341)||(o.drawSeed??1)<1||(o.drawSeed??1)>4294967295)throw Error("探针数或表面采样种子无效");
      const custom7=o.mode==="fixed"&&o.fixed==="CUSTOM7"?G.orbitEditor.normalize(o.local7,c.H+c.tip+v.gap-v.delta):null;
      if(o.mode==="fixed"?!(custom7||ruleById(o.fixed)):o.mode==="custom"?o.n<12||o.n>40:!rules.some(t=>t.id===(o.mode==="D20"?"D20":o.mode+o.n)&&t.n===o.n))throw Error("该规则没有对应的站数");
      const obs=A.observation(c.H+c.tip+v.gap-v.delta,o.known);if(!obs.H)throw Error("已知模式缺少参数");
      if(!Array.isArray(o.custom)||o.custom.length!==4||o.custom.some(q=>!Array.isArray(q)||q.length!==4||q.some((z,i)=>!(Number.isFinite(z)||(i===3&&z===null)))))throw Error("自定义圈参数无效");
      if(o.mode==="custom")A.plan({id:"MANUAL",n:o.n,mode:"U",custom:o.custom},A.observation(obs.T));
      if(o.mode==="fixed"&&!custom7&&!ruleById(o.fixed))throw Error("未找到已冻结的规则");
      if(!["macro","raw","unit"].includes(o.metric??"macro")||!["raw24","shell24","shell96"].includes(o.side??"raw24"))throw Error("不支持此评价口径");
      const y=A.generate(cfg);if(!y.audit.pass)throw Error(y.audit.errors[0].label);
      if(custom7)M.local7=custom7;M.metric=o.metric??(o.version==="TowerOrbit-R5"?"unit":"macro");M.side=o.side||"raw24";M.fixed=o.fixed||"B8U";
      M.n=o.n;M.pose=v;M.prior=o.known;M.custom=o.custom;M.choice=o.mode;M.budget=o.budget;$("budget").value=M.budget;$("guard").checked=!!o.guard;
      M.drawSeed=o.drawSeed??(c.seed+928341);M.probes=o.probes??512;M.replica=typeof o.replica==="string"?o.replica.slice(0,90):null;
      if(!setScene(cfg,{retain:true}))throw Error("几何检查失败");
   }else if(!setScene(cfg))throw Error("载入未通过");
   showTab("work");notify("载入成功")
 }catch(e){notify("未载入 · "+e.message)}
};
G.inspectTemplate=(id,rule)=>{
 M.choice="fixed";M.fixed=rule;M.metric="macro";M.side="shell24";M.probes=512;
 loadPreset(id);M.fixed=rule;configureCounts();updateRoute(true);showTab("work")
};
G.repeatTrial=(name,i,j,choice,res)=>{
 const obj=DB.scenes[name][i],c=obj.config,shift=(obj.shifts||obj.poses)[j];
 const pose={};for(const k of ["gap","start","offset","bearing","delta","pitchErr"])pose[k]=shift[k];
 const replay=ruleById(choice);
 if(!replay)throw Error("这个方案未收录");
 M.metric=$("trialMetric")?.value||"macro";M.side=$("trialSide")?.value||"shell24";
 M.budget=2048;M.probes=res==="prefix"?512:2048;
 M.drawSeed=obj.areaSeed??(obj.drawSeed+58391711);
 M.n=replay.rings7?.[0].n||replay.n||replay.a?.[0]||36;M.choice=/^[UK](18|20)$/.test(choice)?choice[0]:choice==="D20"?"D20":"fixed";
 M.fixed=choice;$("guard").checked=false;
 M.pose=pose;M.prior=obj.prior||{H:c.H,h:2*Math.round((c.levels[0]+c.levels.at(-1))/4)};
 M.replica=c.id+" · 扰动 "+(j+1)+" · "+M.budget+" 点 / "+M.probes+" 探针";
 V.scale=1;M.preview=true;
 if(setScene(c,{retain:true})){showTab("work");$("right").scrollTo(0,0);notify("已按归档工况载入，正在复算")}
};
G.orbitEditor.bind({M,V,open,close,press,updateRoute,configureCounts,setStop,notify,download});
stageControls();loadPreset("S11");showTab(location.hash==="#work"?"work":"experiment");
G.lab={M,view,showTab,component,loadPreset,calculate,session,setStop,DB};
})(globalThis);
