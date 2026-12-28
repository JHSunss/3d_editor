/* TowerOrbit R8 experiment viewer; every numeric table comes from observed rows. */
(function(G){
"use strict";
const $=s=>document.getElementById(s);
const n=(x,d=1)=>x==null?"—":Number(x).toFixed(d),pc=x=>x==null?"—":n(x)+"%",pair=(a,b)=>a+" / "+b;
const cost=x=>Math.abs(x.cost_hi-x.cost_lo)<.01?pc(x.cost_lo):n(x.cost_lo)+"–"+pc(x.cost_hi);
const sub=(l,h)=>Math.abs(l-h)<.01?pc(l):n(l)+"–"+pc(h),sign=a=>(a>0?"+":"")+n(a,2);
const count=(a,b)=>a===b?a:a+"–"+b;
const names={blind8:"首测 · 100 个新布局",confirm8:"补充复核 · 80 个新布局",frame8:"扩展支架 · 40 座",twin8:"对应常规支架 · 40 座",tall8:"高塔 · 30 座"};
const target=["站坪","机柜","塔身","设备","支架","线缆","塔顶"],zkeys=["ground","cabinet","shaft","device","support","cable","crown"];
const sorts={A3:"三腿角钢",A4:"四腿角钢",T3:"三腿钢管",T4:"四腿钢管",M1:"单管"};
const tag=k=>k==="A"?"A*":k;
const f0=(db,d,k,s="all")=>db.summary.find(row=>row.dataset===d&&row.rule===k&&row.part===s);
const csv=(name,rows)=>{
 if(!rows.length)return;
 const quote=x=>'"'+String(x??"").replaceAll('"','""')+'"',keys=Object.keys(rows[0]);
 const lines=[keys.join(","),...rows.map(v=>keys.map(k=>quote(v[k])).join(","))];
 const a=document.createElement("a"),u=URL.createObjectURL(new Blob(["\ufeff"+lines.join("\n")],{type:"text/csv;charset=utf-8"}));
 a.href=u;a.download=name+".csv";a.click();setTimeout(()=>URL.revokeObjectURL(u),12000)
};
const opt=(k,v)=>'<option value="'+k+'">'+v+'</option>';
const card=(t,value,cap,active=false)=>'<div class="kpi '+(active?"selected":"")+'"><div>'+t+'</div><b>'+value+'</b><span>'+cap+'</span></div>';
const note=(v,b=false)=>'<div class="notice '+(b?"amber":"")+'">'+v+'</div>';
const section=(id,i,label,t,b)=>'<section id="'+id+'" class="block"><div class="cap">'+i+'　/　'+label+'</div><h2>'+t+'</h2>'+b+'</section>';
function table(head,rows,cls=""){
 return '<div class="scroll"><table class="research-table '+cls+'"><thead><tr>'+head.map(u=>'<th>'+u+'</th>').join("")+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(q=>'<td>'+q+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>'
}
const live=["B8U","B8K","F8U","F8K","R7U","R7K","MixU","TiltU","TiltK","Plus10","PitchB8U","A"];
const oneOf=(db,key,rule,ref="MixU",part="all")=>db.pairs.find(q=>q.dataset===key&&q.rule===rule&&q.reference===ref&&q.part===part);
const zone=(db,key,rule,z,part="all")=>db.zones.find(q=>q.dataset===key&&q.rule===rule&&q.part===part&&q.region===z);
const pass=q=>q?pair(q.pass_all,q.cases):"—";
function header(db,A){
 const u=f0(db,"confirm8","C8U"),m=f0(db,"confirm8","MixU"),r=f0(db,"confirm8","R7U");
 const e=oneOf(db,"confirm8","C8U");
 $("opening").innerHTML='<div class="hero6 lead7"><div class="heroText"><div class="overline"><i></i>TOWERORBIT　/　R8　·　5280 PX</div><h1>按标心高度选圈数<br>低于 44 米多一圈</h1><p>通用候选 C8U 在低标心段使用四圈、82 站、104 张，高标心段使用三圈、74 站、102 张。底圈相对起飞点 7.5 米，每次曝光前停稳。</p>'+
 '<div class="heroStats"><div><small>模拟耗电　A* 为 100%</small><b>'+cost(u)+'</b></div><div><small>补充复核 · 严格通过</small><b>'+pass(u)+'</b></div></div>'+
 '<div class="heroFoot">80 个新布局，每座 3 组扰动。MixU 通过 '+m.pass_all+' 组，R7U 通过 '+r.pass_all+' 组。相对 MixU 新增 '+e.gain+' 组、失守 '+e.lost+' 组。只计采集段。20 mm 尺寸达标率仍低于 MixU，尚未实飞或训练 3DGS。</div>'+
 '<div class="leadCtas7"><button class="solid" data-target="follow8">查看取舍 ↓</button><button class="ghost" data-target="dispatch8">试改标心读数 ↓</button></div></div>'+
 '<div class="pathPanel7"><div class="pathTop7"><div id="heroPolicy7">'+["C8U","C8K","B8U","B8K","F8U"].map((k,i)=>'<button data-show="'+k+'" aria-pressed="'+(i===0)+'">'+k+'</button>').join("")+'</div><select id="modelHero7" aria-label="示意塔型"></select></div>'+
 '<canvas id="flight7" aria-label="实际光心生成的航线投影，拖动旋转"></canvas><div class="row"><small id="stamp7"></small><small id="energyHero7"></small></div>'+
 '<input id="pathStop" type="range" min="1" value="1" aria-label="逐站检查"><div class="row"><small id="shotMeta7"></small><button class="text-btn" id="jumpHero7">查看三维 ↗</button></div>'+
 '<div class="heroFoot">左右旋转或拖动滑杆。空心环表示同点双拍。距离与电量随样板变化。</div></div></div>'+
 '<div class="shortcuts">'+[["follow8","结论"],["transfer7","站点复核"],["evidence8","漏点"],["compare7","跨塔对照"],["replay7","复算"],["dispatch8","选圈规则"],["pitch8","底圈"],["frames8","支架"],["motion7","耗电"],["size7","尺寸"],["repeat8","敏感性"]].map(([id,t])=>'<button data-target="'+id+'">'+t+'</button>').join("")+'</div>';
 $("opening").querySelectorAll("[data-target]").forEach(b=>b.onclick=()=>$(b.dataset.target).scrollIntoView({behavior:"smooth",block:"start"}));
 G.displayPath(db,A)
}
function transfer(db){
 const row=(name,key)=>{
    const b=f0(db,"original8",key,name),q=f0(db,"perturb8",key,name);
    if(!b)return [];
    const h=zone(db,"original8",key,"support",name),z=zone(db,"perturb8",key,"support",name);
    const g=oneOf(db,"perturb8",key,"MixU",name);
    return [tag(key),pass(b),pc(h.G),pass(q),z?pc(z.G):"—",z?z.failed:"—",g?pair(g.gain,g.lost):"对照",q?cost(q):"—"]
 };
 const a=f0(db,"perturb8","B8U","BlockR"),b=f0(db,"perturb8","B8U","5406");
 let t=note("BlockR 参与了选线，原 12 个工况用于检查上层横担能否恢复。5406 在 R8 选线中留出。另给每座站点换 36 组相机条件和新面积样本，结果依然只代表两套几何。",true);
 t+='<div class="kpis ranks6">'+card("BlockR · B8U",pass(a),"新扰动下全站严格通过",true)+card("5406 · B8U",pass(b),"新扰动下全站严格通过")+card("独立合成布局 · B8U",pair(f0(db,"blind8","B8U").robust,100),"同一座塔三组全过")+'</div>';
 for(const s of ["BlockR","5406"]){
    t+='<h3>'+s+(s==="BlockR"?"　·　支架校准站":"　·　跨站复核")+'</h3>'+
    table(["规则","原 12 组","原支架 G3","新 36 组","新支架 G3","新支架失败","对 MixU 新增 / 失守","新相对耗电"],["MixU","R7U","B8U","B8K","F8U","F8K","Plus10","TiltU"].map(k=>row(s,k)).filter(x=>x.length))
 }
 const frames=db.parts?.filter(x=>x.site==="BlockR"&&x.part==="frames"&&["R7U","MixU","B8U","F8U"].includes(x.rule))||[];
 if(frames.length)t+='<h3>原来漏掉的上层横管和双横臂</h3>'+table(["规则","局部 G3","放开画框后的上限","对支架全区的净变化"],frames.map(q=>[q.rule,pc(q.G),pc(q.ideal),sign(q.net_pp)+" 个百分点"]))+'<p class="note">以 R7U 相同的外露点为基准。局部 G3 解释一个部位的变化，正式判定仍按整个支架区检查。</p>';
 t+='<p>新增扰动包含 0.5、1 和 1.35 m 标心偏移、−2 到 +2 m 起飞高差、间距与粗先验误差。1.35 m 是扩展压力条件。5406 的部分尺寸与遮挡为估计。不得将 36 个工况等同于 36 个实站。</p>';
 const dense=db.dense.filter(q=>q.part==="BlockR"&&q.dataset==="perturb8"&&["B8U","MixU","R7U","F8U"].includes(q.rule)&&q.probes===2048);
 if(dense.length)t+='<details><summary>支架分数靠近 80% 时，抽样会改变结论吗？</summary><p>对 BlockR 新的 36 组扰动另取三批各 4,096 个支架面积样本，所有姿态共用同一批点。观察各次抽样是否分别落在门槛两侧。仅支架诊断，不改正式判定。</p>'+
 table(["规则","原支架通过","三批合并支架通过","跨越 80% 的工况","合并后最小 G3"],dense.map(q=>[q.rule,q.old_support,q.dense_support,q.straddles,pc(q.min_G)]))+'</details>';
 t+='<div id="evidence8"></div>';
 return section("transfer7","01","TRANSFER","加回上层侧视，支架经得起新扰动吗？",t)
}
function fleetPanel(db){
 if(!db.scenes.confirm8)return "";
 const low=db.branches.find(q=>q.dataset==="confirm8"&&q.rule==="C8U"&&q.turns===4);
 const high=db.branches.find(q=>q.dataset==="confirm8"&&q.rule==="C8U"&&q.turns===3);
 const crossover=(85-high.mean)/(low.mean-high.mean),sample=low.n/(low.n+high.n);
 return '<h3>你的塔群能省到 15% 吗？</h3><div class="fleet8"><div><div class="row"><label for="ratio8">标心 T 低于 44 m 的任务占比</label><output id="fraction8"></output></div>'+
 '<input type="range" min="0" max="100" step="0.1" id="ratio8" value="'+n(100*sample,1)+'"><div class="buttons8">'+
 [[0,"全三圈"],[n(sample*100,1),"复核样本"],[50,"各一半"],[100,"全四圈"]].map(([v,t])=>'<button class="light" data-ratio="'+v+'">'+t+'</button>').join("")+'</div>'+
 '<p class="note">在组内任务构成和耗电假设不变时，四圈任务占比约 '+pc(crossover*100)+' 是 C8U 平均耗电上端达到 85% 的分界。滑杆仅按补充组的分段均值加权。</p></div>'+
 '<div id="fleetResult8"></div></div>'
}
function renderFleet(db){
 if(!$("ratio8"))return;
 const calc=()=>{
    const r=+$("ratio8").value/100;
    $("fraction8").textContent=pc(r*100);
    $("fleetResult8").innerHTML=["C8U","B8U"].map(k=>{
       const a=db.branches.find(q=>q.dataset==="confirm8"&&q.rule===k&&q.turns===4),b=db.branches.find(q=>q.dataset==="confirm8"&&q.rule===k&&q.turns===3);
       const lo=r*a.lower+(1-r)*b.lower,hi=r*a.mean+(1-r)*b.mean;
       return '<div><div class="row"><b>'+k+' · 模拟耗电</b><strong>'+sub(lo,hi)+'</strong></div><div class="bar8"><i style="width:'+hi+'%"></i><em style="width:'+lo+'%"></em><s></s></div><small>节电 '+sub(100-hi,100-lo)+'　·　'+(hi<=85?"平均上端未超 85%":"平均上端超过 85%")+'</small></div>'
    }).join("")
 };
 document.querySelectorAll("[data-ratio]").forEach(b=>b.onclick=()=>{$("ratio8").value=b.dataset.ratio;calc()});
 $("ratio8").oninput=calc;calc()
}
function summary8(db){
 const ref="confirm8";
 const list=["MixU","R7U","B8U","C8U","C8K","F8U","F8K"];
 function size(k,mm=20,cond="all"){
    const r=db.sizes.find(q=>q.dataset===ref&&q.condition===cond&&q.kind==="all"&&q.rule===k);return r?pc(r["rate"+mm]):"—"
 }
 const common=db.costs.find(q=>q.dataset===ref&&q.rule==="C8U"&&q.reference==="MixU");
 const extra=db.newdelta.find(q=>q.condition==="all"&&q.rule==="C8U"&&q.control==="MixU"&&q.kind==="radio"&&q.mm===20);
 const out='<div class="readout8"><div><div class="cap">DECISION　/　选择条件</div><h3>全塔与塔下，优先复核 C8U</h3><p>只需人工标心读数。它保留了这批对照中原四圈 A* 所有通过工况。与 MixU 同时通过的 '+common.common+' 组，再以 MixU 为分母节电 '+sub(common.paired_saving_sqrt,common.paired_saving_linear)+'。</p></div>'+
 '<div><div class="cap">LIMIT　/　尺寸限制</div><h3>若有 20 mm 硬要求，优先看固定四圈</h3><p>有理想鳍片匹配时，C8U 对 MixU 的射频箱体达标率变化 '+(extra?sign(extra.d_pp):"—")+' 个百分点。F8U 不依赖塔高和挂高。F8K 使用两项先验，两套四圈都牺牲一部分节电。</p></div></div>';
 return out+table(["独立 80 座","七区与共视","严格通过","塔下通过","整塔全过","20 mm 达标","50 mm 达标","耗电"],list.map(k=>{
   const q=f0(db,ref,k);return [k,q.area,pass(q),pair(q.ground,q.cases),pair(q.robust,q.sites),size(k),size(k,50),cost(q)]
 }))+'<p class="note">拟合按设备台次统计，含鳍片匹配。整塔全过要求三次扰动均严格通过。没有一条候选通过全部工况。表格沿用同一曝光和成像模型，尚未得到实际 3DGS 重建质量和实测电量的校准。</p>'
}

function confirmation(db){
 if(!db.scenes.confirm8)return "";
 const refs=["A","MixU","R7U","TiltU","B8U","F8U","C8U","B8K","F8K","C8K"];
 const x=f0(db,"confirm8","C8U"),b=f0(db,"confirm8","B8U");
 const a=oneOf(db,"confirm8","C8U","MixU");
 let t=summary8(db)+note("补充试验来自首测发现的支架风险。保留 44 m 切换点，把低标心段换为 F8U 的四圈，高标心段沿用 B8U 或 B8K 的三圈。新组合叫 C8U 和 C8K。下面的 80 座塔没有参与设计，也没有与最初 100 座合算。");
 t+='<div class="kpis ranks6">'+card("C8U · 新布局",pass(x),"相对 MixU 新增 "+a.gain+" 组，失守 "+a.lost+" 组",true)+
     card("C8U · 相对 A* 节电",sub(100-x.cost_hi,100-x.cost_lo),x.above85+" 个工况耗电超过 85%")+
     card("C8U · 两站偏心 1 m",pass(f0(db,"offset8","C8U","BlockR"))+"　"+pass(f0(db,"offset8","C8U","5406")),"左为 BlockR，右为 5406，各 24 组")+'</div>';
 t+='<p>低段从 76 站、96 张增加至 82 站、104 张。高段不变。固定四圈 F8U 保留额外的侧向光心。TiltU 则是 R7U 只改底圈俯仰的对照。</p>'+
 table(["规则","新塔严格","三次全过","塔下通过","失守 MixU","平均相对耗电","BlockR · 1 m","5406 · 1 m"],refs.map(k=>{
   const v=f0(db,"confirm8",k),p=oneOf(db,"confirm8",k,"MixU");
   return [tag(k),pass(v),pair(v.robust,v.sites),pair(v.ground,v.cases),p?p.lost:"对照",cost(v),pass(f0(db,"offset8",k,"BlockR")),pass(f0(db,"offset8",k,"5406"))]
 }));
 const c=oneOf(db,"confirm8","C8U","B8U"),tk=oneOf(db,"confirm8","C8K","C8U");
 t+='<p>C8U 换低段后相对 B8U 新增 '+c.gain+' 组，失守 '+c.lost+' 组。两模型中较高的平均耗电变化 '+sign(x.cost_hi-b.cost_hi)+' 个百分点。已知参数分支 C8K 相对 C8U 新增 '+tk.gain+' 组，失守 '+tk.lost+' 组。</p>';
 t+='<details><summary>把能耗按低段、高段分开，怎么看预算？</summary>'+
 table(["规则","圈数","工况","严格通过","平均耗电","最高单次","超过 85%"],db.branches.filter(q=>q.dataset==="confirm8"&&["C8U","B8U","C8K","F8U"].includes(q.rule)).map(q=>[q.rule,q.turns,q.n,q.strict,sub(q.lower,q.mean),pc(q.peak),q.above85]))+
 '<p>组均值由塔群的标心高度分布决定。单站需用下面的选圈器查看实际读数。低段四圈比高段三圈更费电，平均值无法替代单次预算。</p></details>';
 const alias={T_only:"只读标心 T",with_prior:"加入粗先验",true_mean:"给出准确中点",minus4:"层差低估 4 m",minus2:"层差低估 2 m",plus2:"层差高估 2 m",plus4:"层差高估 4 m"};
 const risk=db.priorRisk8.find(r=>r.dataset==="confirm8");
 t+='<details><summary>已知塔高和挂高，为什么仍保留通用方案？</summary><p>只取补充组内 T ≥ 44 m 的 '+risk.n+' 组，保持实际几何、相机扰动和外露点不变。层差指钢顶高度减去最上、最下主挂层中心的平均值。依次改变规划器收到的两项数值。对比基准为只读 T。</p>'+
 table(["信息条件","严格通过","新增 / 失守","支架失败","塔身失败","线缆失败","耗电上端"],db.prior8.filter(q=>q.dataset==="confirm8").map(q=>[alias[q.rule],pair(q.passed,q.n),pair(q.new,q.lost),q.support_bad,q.shaft_bad,q.cable_bad,pc(q.energy)]))+
 '<p>从低估 4 m 到高估 4 m，'+risk.uncertain+' 组会翻转判定。可用先验不能自动保证更好的结果。两种分支在低标心段使用相同的四圈。</p></details>';
 const cap=db.bands8.find(q=>q.dataset==="confirm8"&&q.plan==="C8U"&&q.model==="linear");
 t+=fleetPanel(db)+note('按 80 座塔成组重抽样，C8U 线性模型平均耗电的 95% 区间是 '+n(cap.lo95,2)+'%–'+n(cap.hi95,2)+'%。85% 落在区间内。这个估计未包含真实风场、飞控和电池状态的不确定性。',true);
 t+='<details><summary>5406 的三次失守，受设备边界抽样影响吗？</summary><p>统一使用补充的 1 m 偏心工况，保持所有相机、区域与遮挡不变，只改每台矩形设备六个边界的检查。正式结果用外露 24 点一列。</p>'+
 table(["站点","方案","原始候选 24 点","外露 24 点","外露 96 点","忽略六边前"],["BlockR","5406"].flatMap(site=>["MixU","B8U","C8U","F8K"].map(k=>{
     const a=v=>db.ends8.find(x=>x.site===site&&x.rule===k&&x.version===v);
     return [site,k,...["raw24","shell24","shell96"].map(v=>pair(a(v).passed,a(v).n)),a("shell24").prior_to_exposure_guard]
 })))+'<p>加密到 96 点后仍只需每端两个达标点，满足条件的机会变多。5406 的 C8U 从 21 组变为 24 组，只说明采样敏感，不计为航线收益。</p></details>';
 t+='<div class="leadCtas7 ask8"><button class="solid" id="goConfirm8">对照独立复核组 ↓</button><button class="light" id="goC8">用自己的 T 推演 ↓</button></div>';
 return section("follow8","00","DECISION","省电、全站覆盖与设备尺寸怎么取舍？",t)
}
function jumpNew(db){
 if(!db.scenes.confirm8)return;
 $("goConfirm8").onclick=()=>{
    $("dataset7").value="confirm8";$("dataset7").dispatchEvent(new Event("change"));$("compare7").scrollIntoView({behavior:"smooth",block:"start"})
 };
 $("goC8").onclick=()=>{$("simPlan8").value="C8U";$("simPlan8").dispatchEvent(new Event("change"));$("dispatch8").scrollIntoView({behavior:"smooth",block:"start"})}
}

function comparison(db){
 const opts=Object.keys(names).filter(k=>db.scenes[k]);
 return section("compare7","02","TRADE-OFF","同一批塔，对比质量和电量",
  '<div class="choose6"><label>选择试验组<select id="dataset7">'+opts.map(k=>opt(k,names[k])).join("")+'</select></label>'+
  '<label>判定口径<select id="metric7"><option value="pass_all">严格 · 设备只取外露面</option><option value="legacy">R6 原始边界抽样</option><option value="area">七区与共视</option><option value="robust">整塔三次都严格通过</option></select></label></div>'+
  '<div id="totals7"></div><div id="plot7"></div><div id="trend7"></div><div class="row row6"><h3>点选方案查看分区与成败变化</h3><button class="text-btn" id="downloadSubset">下载本组表格 ↓</button></div>'+
  '<div id="candidates7"></div><div id="focus7"></div><div id="matrix7"></div>'+
  '<details><summary>何时可以认为质量得到了保留？</summary><p>全站通过要求七区分别达到 G3 ≥ 80%、D3 ≥ 60%，所有快门事件的共视图连通、圈序有效、塔身没有高度空段。严格判定再要求塔身八段各有至少 8 个外露点、D3 ≥ 60%，每台矩形设备六个方向的边界都得到支持。</p>'+
  '<p>主判定只在各自设备的外露表面抽取每端最多 24 点。R6 原边界检查可能抽中端盖内部点，另列作参照。通过数相同的两个方案也可能在不同塔上失守。只有原本通过的工况全部保住，才能说该测试集没有退步。</p></details>')
}
function chart(rows,key,field){
 const series=rows.map(t=>({k:t.rule,s:100*t[field]/(field==="robust"?t.sites:t.cases),e:t.cost_hi}));
 const X=v=>49+(v-66)*704/38,Y=v=>229-v*1.98;
 let code='<svg viewBox="0 0 780 274" class="scatter7" role="img" aria-label="耗电上端与通过率分布"><rect x="49" y="31" width="'+(X(85)-49)+'" height="198" rx="3" fill="#e1f4ec"/>';
 for(const y of [0,25,50,75,100])code+='<line x1="49" x2="754" y1="'+Y(y)+'" y2="'+Y(y)+'" stroke="#d3e2e4"/><text x="39" text-anchor="end" y="'+(Y(y)+4)+'">'+y+'%</text>';
 for(const x of [70,75,80,85,90,95,100]){
   code+='<line x1="'+X(x)+'" x2="'+X(x)+'" y1="31" y2="229" stroke="'+(x===85?"#329e84":"#dee9e9")+'" stroke-dasharray="'+(x===85?"5 3":"2 3")+'"/><text x="'+X(x)+'" y="246" text-anchor="middle">'+x+'%</text>'
 }
 code+='<text x="49" y="18">通过率 ↑</text><text x="402" y="267" text-anchor="middle">模拟耗电上端　A* = 100% →</text><text x="'+X(84.5)+'" text-anchor="end" y="217" fill="#197664">目标上端 ≤ 85%</text>';
 const colors=k=>k===key?"#dd7637":k==="MixU"?"#254a6a":k.includes("K")?"#5678ad":"#148272";
 for(const o of series.slice().sort((a,b)=>Number(a.k===key)-Number(b.k===key))){
    const name=tag(o.k);
    code+='<g data-key="'+o.k+'"><title>'+name+'　耗电上端 '+pc(o.e)+'，通过率 '+pc(o.s)+'</title><circle cx="'+X(o.e)+'" cy="'+Y(o.s)+'" r="'+(o.k===key?7:4.7)+'" fill="'+colors(o.k)+'" stroke="#fff" stroke-width="1.5"/>';
    if(o.k===key)code+='<text x="'+(X(o.e)+(o.e>96?-9:9))+'" text-anchor="'+(o.e>96?"end":"start")+'" y="'+(Y(o.s)-9)+'" font-weight="700">'+name+'　'+pc(o.s)+'</text>';
    code+="</g>"
 }
 return code+"</svg>"
}
function matrix(db,set,rule){
 const data=db.atlas[set]?.[rule],sites=db.scenes[set],dst=$("matrix7");
 if(!data){dst.innerHTML="";return}
 const types=Object.keys(sorts),slots=k=>sites.map((v,i)=>v.config.type===k?i:-1).filter(t=>t>=0);
 const m=slots("A3").length;
 const why=v=>[...target,"共视","高度顺序","塔身八段","设备边界"].filter((_,j)=>v&(1<<j)).join("、");
 const marks=["","×","△","✓"],quality=["","未通过","仅七区通过","严格通过"];
 const cells=k=>slots(k).map(i=>'<div class="three6">'+data.slice(3*i,3*i+3).map((q,j)=>'<button class="level'+q[0]+'" data-sample="'+(3*i+j)+'" title="'+sites[i].config.id+' · '+(j+1)+'　'+quality[q[0]]+' '+why(q[1])+'">'+marks[q[0]]+'</button>').join("")+'</div>').join("");
 const total=k=>slots(k).reduce((a,j)=>a+data.slice(j*3,j*3+3).filter(t=>t[0]===3).length,0);
 dst.innerHTML='<div class="row caseTitle"><h3>'+tag(rule)+'　逐塔结果</h3><div class="keys6"><span>✓ 严格通过</span><span>△ 仅七区通过</span><span>× 未通过</span></div></div>'+
  '<p class="note">每列一个同类布局，三个格子为三次扰动。下图始终使用严格判据。可左右移动并点击任意工况。</p>'+
  '<div class="scroll"><div class="matrix6" style="--columns:'+m+';min-width:'+(m*57+177)+'px"><b>塔型</b>'+Array.from({length:m},(_,j)=>'<b>'+String(j+1).padStart(2,"0")+'</b>').join("")+'<b>严格通过</b>'+
  types.map(k=>'<label>'+sorts[k]+'</label>'+cells(k)+'<b>'+pair(total(k),m*3)+'</b>').join("")+'</div></div><div id="caseRead7" class="readCase6"></div>';
 function pick(a){
    const i=Math.floor(a/3),j=a%3,c=sites[i].config,v=data[a],miss=why(v[1]);
    dst.querySelectorAll("button[data-sample]").forEach(q=>q.classList.toggle("picked6",+q.dataset.sample===a));
    $("caseRead7").innerHTML='<div><b>'+c.id+' · 扰动 '+(j+1)+'　'+quality[v[0]]+'</b><p>钢顶 '+c.H+' m　标心 T '+v[2]+' m　上端 '+v[4]+'%　'+v[6]+' 站 / '+v[7]+' 张　最小余量 '+v[3]+' 个百分点</p>'+
         (miss?'<p class="miss">需核查　'+miss+'</p>':'')+'</div><button class="solid" id="send7">载入这一组 ↗</button>';
    $("send7").onclick=()=>{choose(set,rule,i);$("trialMetric").value="macro";$("trialSide").value="shell24";$("trialPose").value=j;readTrial();G.repeatTrial(set,i,j,rule,"full")}
 }
 dst.onclick=e=>{const b=e.target.closest("[data-sample]");if(b)pick(+b.dataset.sample)};
 pick(Math.max(0,data.findIndex(v=>v[0]===1)))
}
function renderComparison(db){
 let selected="C8U";$("dataset7").value="confirm8";
 function render(){
    const set=$("dataset7").value,field=$("metric7").value,den=field==="robust"?"sites":"cases";
    const list=db.summary.filter(q=>q.dataset===set&&q.part==="all"),mix=list.find(q=>q.rule==="MixU");
    list.sort((a,b)=>b[field]-a[field]||a.cost_hi-b.cost_hi);
    if(!list.some(q=>q.rule===selected))selected=list[0].rule;
    const q=list.find(v=>v.rule===selected);
    const cases=pair(q[field],q[den]),difference=q[field]-mix[field];
    const current=oneOf(db,set,selected),from7=oneOf(db,set,selected,"R7U");
    const graph=db.zones.filter(v=>v.dataset===set&&v.rule===selected);
    $("totals7").innerHTML='<div class="kpis ranks6">'+card(tag(q.rule)+" · 当前口径",cases,"对照 MixU　"+pair(mix[field],mix[den]),true)+
    card("模拟耗电指数",cost(q),"最高单次 "+pc(q.worst_cost)+" · "+q.above85+" 次超过 85%")+
    card("停点 / 曝光",count(q.stops_min,q.stops_max)+" / "+count(q.photo_min,q.photo_max),"平均航程 "+n(q.distance)+" m")+'</div>';
    $("plot7").innerHTML=chart(list,selected,field);
    $("trend7").innerHTML='<p class="note">每点一条规则。左上方表示耗电较低且通过率较高。图中橙色为已选方案，深蓝为 MixU。选择表格行可以分辨接近或重叠的点。耗电上下端是两种步长模型的组均值。</p>';
    const heads=["方案","圈数","停点 / 照片","七区通过","严格通过","整塔全过","耗电","平均距离"];
    $("candidates7").innerHTML='<table class="research-table list6"><thead><tr>'+heads.map(h=>'<th>'+h+'</th>').join("")+'</tr></thead><tbody>'+list.map(v=>'<tr class="'+(v.rule===selected?"chosen6":"")+'" data-key="'+v.rule+'"><td><button class="text-btn">'+tag(v.rule)+'</button></td><td>'+count(v.rings_min,v.rings_max)+'</td><td>'+count(v.stops_min,v.stops_max)+' / '+count(v.photo_min,v.photo_max)+'</td><td>'+pair(v.area,v.cases)+'</td><td>'+pair(v.pass_all,v.cases)+'</td><td>'+pair(v.robust,v.sites)+'</td><td>'+cost(v)+'</td><td>'+n(v.distance)+' m</td></tr>').join("")+'</tbody></table>';
    function handle(e){const btn=e.target.closest("[data-key]");if(!btn)return;selected=btn.dataset.key;render()}
    $("candidates7").onclick=$("plot7").onclick=handle;
    $("focus7").innerHTML='<div class="detail6"><div class="row"><h3>'+(db.names[selected]||tag(selected))+'　未达标工况</h3><button class="light" id="jumpTrial7">选择布局 ↘</button></div><div class="zones6">'+zkeys.map((t,i)=>{
      const v=graph.find(z=>z.region===t);
      return '<div><span>'+target[i]+'</span><b class="'+(v.failed?'miss':'ok')+'">'+v.failed+' 次</b><small>G3 '+pc(v.G)+'</small><small>D3 '+pc(v.D)+'</small></div>'
    }).join("")+'</div><p>七区通过 '+q.area+'，八段加严后 '+q.band+'，再检查逐台外形后 '+q.pass_all+'。设备原边界抽样严格通过 '+q.legacy+'，共视断开 '+q.open_graph+' 次。</p>'+
    (current?'<p>严格判据对比 MixU，新通过 '+current.gain+' 次，失守 '+current.lost+' 次。配对差值 '+sign(current.pp)+' 个百分点，按塔重抽样的 95% 区间 ['+n(current.low95,2)+'，'+n(current.high95,2)+']。</p>':'')+(from7?'<p>对比 R7U，新增 '+from7.gain+' 次，失守 '+from7.lost+' 次。两种规则应同时核查平均耗电和原本通过但新方案失败的塔。</p>':'')+'</div>';
    $("jumpTrial7").onclick=()=>{choose(set,selected);$("replay7").scrollIntoView({behavior:"smooth"})};
    matrix(db,set,selected);
    $("downloadSubset").onclick=()=>csv("R8_"+set,list)
 }
 $("dataset7").onchange=()=>{selected=$("dataset7").value==="confirm8"?"C8U":"B8U";render()};$("metric7").onchange=render;
 render()
}
let activeDB;
function choose(set,rule,model=0){
 const db=activeDB,items=db.scenes[set],cells=db.atlas[set],m=$("trialModel"),r=$("trialRule");
 $("trialSet").value=set;
 m.innerHTML=items.map(({config:c},i)=>opt(i,c.id+" · "+sorts[c.type]+" · "+c.H+" m")).join("");
 m.value=model;
 r.innerHTML=Object.keys(cells).map(k=>opt(k,db.names[k]||k)).join("");
 r.value=rule in cells?rule:"MixU";readTrial()
}
function readTrial(){
 const c=activeDB.atlas[$("trialSet").value][$("trialRule").value][3*Number($("trialModel").value)+Number($("trialPose").value)];
 $("trialRead").textContent="归档主判定　"+["","未通过","仅七区通过","严格通过"][c[0]]+"　·　"+c[6]+" 站 / "+c[7]+" 张　·　能耗上端 "+pc(c[4])+"　·　七区最小余量 "+n(c[3],2)+" 个百分点";
}
function replay(db){
 return section("replay7","03","LABORATORY","把一个工况带进三维工作台",
   '<p>所有布局可离线复算。默认使用归档的 2,048 个分区面积样本、2,048 个外露性探针与相同扰动。改用其他口径可查看细节敏感度。</p><div class="grid7">'+
   '<label>试验组<select id="trialSet">'+Object.keys(db.scenes).map(k=>opt(k,names[k])).join("")+'</select></label>'+
   '<label>塔型与编号<select id="trialModel"></select></label><label>姿态组合<select id="trialPose">'+[0,1,2].map(j=>opt(j,"扰动 "+(j+1))).join("")+'</select></label>'+
   '<label>航线<select id="trialRule"></select></label><label>评价目标<select id="trialMetric">'+$("criterion").innerHTML+'</select></label>'+
   '<label>设备边界<select id="trialSide">'+["shell24","raw24","shell96"].map(k=>opt(k,$("boxMethod").querySelector("option[value="+k+"]").textContent)).join("")+'</select></label></div>'+
   '<div class="row trialLine7"><span id="trialRead"></span><button class="solid" id="start7">在工作台复算 ↗</button></div>')
}
function presetReplay(db){
 $("trialSet").onchange=()=>choose($("trialSet").value,$("trialRule").value);
 for(const id of ["trialModel","trialPose","trialRule"])$(id).onchange=readTrial;
 $("start7").onclick=()=>G.repeatTrial($("trialSet").value,+$("trialModel").value,+$("trialPose").value,$("trialRule").value,"full");
 choose("confirm8","C8U")
}
function dispatch(db){
 return section("dispatch8","04","SWITCH","44 米指的是标心读数 T",
 '<p>在塔顶标心后，飞机相对起飞点的读数就是 T。通用方案只读这个数。已知参数版另读钢顶高度 H 和一个粗挂高 h，两者都不读取设备方位和数量。</p>'+
 '<div class="routeGrid8"><div class="form8"><label>选择方案<select id="simPlan8">'+["C8U","C8K","B8U","B8K","F8U","F8K","R7U","R7K","TiltU","TiltK","MixU"].map(k=>opt(k,db.names[k])).join("")+'</select></label>'+
 '<div class="row"><label for="topValue8">标心读数 T</label><output id="T8"></output></div><input id="topValue8" min="25" max="68" step=".1" value="38" type="range">'+
 '<div class="buttons8"><button class="light" data-height="34">34 m</button><button class="light" data-height="43.9">43.9 m</button><button class="light" data-height="44">44 m</button><button class="light" data-height="58">58 m</button></div>'+
 '<div id="aux8" hidden><label>钢顶高度 H / m<input id="steel8" type="number" min="20" max="64" step=".1" value="33"></label><label>粗挂高 h / m<input id="hang8" type="number" min="2" max="64" step=".1" value="26"></label><p class="note">调节 T 时保持先验输入不变，方便单独检查切换。请使用与站点相符的输入。</p></div></div>'+
 '<div class="explore8"><div id="recap8"></div><div id="curve8"></div></div></div><div id="schedule8"></div>'+
 '<p class="note">停点取等角单元，半径与高度在每个单元的中点插值。表里显示实际首站与末站。角度向下为负，底圈相对起飞点，其他圈从 T 换算。此处只计算指令和模拟耗电，重算遮挡需要进入工作台。</p>'+
 '<h3>首测的预算方案与固定四圈如何分配？</h3>'+
 table(["方案","圈数","T 范围 / m","工况","严格通过","停点 / 照片","耗电","超过 85%"],db.branches.filter(q=>q.dataset==="blind8"&&["B8U","B8K","F8U","F8K"].includes(q.rule)).map(q=>[q.rule,q.turns,n(q.minT)+"–"+n(q.maxT),q.n,q.strict,q.nlow+" / "+q.plow,sub(q.lower,q.mean),q.above85]))+
 '<h3>读数在边界附近时，换圈会带来什么变化？</h3>'+
 table(["试算切换点","换了圈数","严格通过","新增 / 失守","三次全过","平均模拟能耗"],db.cut.filter(q=>q.mode==="U").map(q=>[q.threshold+" m",q.moved,pair(q.passed,q.n),pair(q.added,q.lost),pair(q.all3,100),sub(q.root,q.linear)]))+
 '<p>针对 B8U 的正式切换点锁定在 44 m。其余切换点只做敏感性检查，低段和高段在同一站、同一扰动下配对复算。靠近分界时，标心读数的小变化可能让整条预设路线改变。表中没有用测试结果重新选线。</p>')
}
function runSimulator(db,A){
 const field=$("topValue8"),plan=$("simPlan8");
 function draw(){
   const k=plan.value,T=Number(field.value),H=$("steel8").valueAsNumber,h=$("hang8").valueAsNumber;
   $("T8").textContent=n(T)+" m";
   const q=db.policies.find(r=>r.id===k);$("aux8").hidden=q.mode!=="K";
   const route=v=>A.scheduled(q,A.observation(v,q.mode==="K"?{H,h}:null));
   try{
     if(q.mode==="K"&&(!(H>=20&&H<=64)||!(h>=2&&h<=H)))throw Error("请检查钢顶和粗挂高，h 不能超过 H。");
     const v=route(T),e=A.cost(v);
     $("recap8").innerHTML='<div><span>相对耗电</span><b>'+sub(e.min,e.max)+'</b></div><div><span>'+v.rings.length+' 圈 · '+n(e.L)+' m</span><b>'+e.stops+' 站 / '+e.photos+' 张</b></div>';
     let graph='<svg viewBox="0 0 510 176" class="curveSVG8" role="img" aria-label="随标心读数变化的两种耗电指数">';
     const X=t=>36+(t-25)*10.5,Y=x=>149-(x-67)*3.93;
     for(const y of [70,75,80,85,90,95,100])graph+='<path d="M36 '+Y(y)+' H488" fill="none" stroke="'+(y===85?"#be8055":"#d4e3e4")+'" stroke-dasharray="3 3"/><text x="30" y="'+(Y(y)+4)+'" text-anchor="end">'+y+'%</text>';
     for(const x of [25,34,44,54,64])graph+='<text x="'+X(x)+'" y="168" text-anchor="middle">'+x+' m</text>';
     const values=Array.from({length:431},(_,i)=>{const t=25+i/10,w=route(t);return [t,A.cost(w),w.rings.length]});
     for(const [key,color] of [["min","#4599b4"],["max","#007667"]]){
       const path=values.map(([t,e,r],i)=>(i===0||r!==values[i-1][2]?"M":"L")+X(t).toFixed(1)+" "+Y(e[key]).toFixed(1)).join(" ");
       graph+='<path d="'+path+'" stroke="'+color+'" stroke-width="2.4" fill="none"/>'
     }
     if(q.alt)graph+='<path d="M'+X(q.trigger)+' 14 V150" stroke="#a86c48" stroke-dasharray="4 3"/><text x="'+(X(q.trigger)+5)+'" y="16">换圈</text>';
     graph+='<path d="M'+X(T)+' 20 V150" stroke="#254856"/>'+["min","max"].map(key=>'<circle cx="'+X(T)+'" cy="'+Y(e[key])+'" r="4.5" fill="#da783c" stroke="white"/>').join("")+'</svg>';
     $("curve8").innerHTML=graph+'<small>蓝线为两模型下端，绿线为上端，虚线标出 85% 预算。</small>';
     const list=v.rings.map((r,i)=>{
        const t=G.orbitEditor.desc(v,i);
        return [i+1,t.n,t.frameCount,t.radius,t.height,t.pitch,t.phase+"°"]
     });
     $("schedule8").innerHTML=table(["圈","停点","曝光","半径 / m","相对起飞点 / m","俯仰指令","相位偏移"],list)+(!v.order?note("当前组合的高度顺序未满足模拟要求。",true):"")
   }catch(e){$("recap8").textContent=e.message;$("schedule8").textContent="";$("curve8").textContent=""}
 }
 for(const k of ["topValue8","steel8","hang8","simPlan8"])$(k).oninput=draw;
 plan.onchange=draw;
 document.querySelectorAll("[data-height]").forEach(q=>q.onclick=()=>{field.value=q.dataset.height;draw()});
 draw()
}
function low(db){
 const levels=[4.5,5.5,6.5,7.5,8.5,9.5,10.5],pitch=[-20,-24,-27,-30,-33,-36];
 const grid=table(["底圈高度",...pitch.map(v=>v+"°")],levels.map(h=>[n(h)+" m",...pitch.map(p=>{
   const r=db.bottom.find(q=>q.rule!=="MixU"&&q.height===h&&q.pitch===p);
   return r?'<button data-lower="'+r.rule+'" class="box8" style="--c:'+Math.max(.05,Math.min(1,(r.hits/r.n-.63)*3.35))+'">'+r.hits+'</button>':"—"
 })]),"heat8");
 const t=db.pairs.filter(q=>["blind8","tall8","frame8"].includes(q.dataset)&&((q.rule==="TiltU"&&q.reference==="R7U")||(q.rule==="PitchB8U"&&q.reference==="B8U")));
 return section("pitch8","05","GROUND","降低底圈，能拍到更多机柜吗？",
  '<p>固定 R7U 的上两圈和底圈的 15 m 半径、28 个停点，单独改变底圈高度与俯仰角。每格是 60 个开发布局共 180 组扰动的严格通过数。点击数字查看分区变化。</p>'+grid+'<div id="lowerDetail8"></div>'+
  '<h3>再检验一次底圈从 −27° 改为 −20° 的影响</h3>'+
  table(["独立组","固定的上部规则","−27° 通过","−20° 通过","新增 / 失守"],t.map(q=>{
    const flip=q.rule==="PitchB8U";return [names[q.dataset],flip?"B8U":"R7U",flip?q.passes:q.baseline_passes,flip?q.baseline_passes:q.passes,flip?pair(q.lost,q.gain):pair(q.gain,q.lost)]
  }))+'<p>两种角度都有相同的独立光心和快门数量。底圈可能同时覆盖塔身和线缆。修改角度会改变构图、遮挡后的可见范围和共视。</p>'+
  '<h3>单管塔的线缆，能用底圈多拍一张补回来吗？</h3><p>在补充组里，C8U 的 11 次线缆失败均在单管塔。保持全部 C8U 光心，试算底圈隔站换拍、同站加拍。下表为看过缺口后的诊断，不参加正式选线。</p>'+
  table(["底圈动作","严格通过","线缆区恢复","塔下失守","照片","平均相对耗电"],db.groundExtra.filter(q=>q.group==="all").map(q=>[({C8U:"保留 −20°",SwapOdd0:"奇数站换平拍",SwapEven0:"偶数站换平拍",SwapOdd10:"奇数站换 −10°",SwapEven10:"偶数站换 −10°",AddAll0:"每站加平拍",AddAll10:"每站加 −10°"})[q.rule],pair(q.passed,q.n),q.cable_restored,q.base_lost,count(q.min_photos,q.max_photos),sub(q.q05,q.q1)]))+
  note("保留 −20° 并在每站加拍另一个角度，全站只多通过两组。隔站换拍会丢掉部分原本合格的塔下工况。正式候选保留单拍。"))
}
function showLow(db){
 const f=k=>{
    const v=db.bottom.find(q=>q.rule===k);
    $("lowerDetail8").innerHTML=note(n(v.height)+" m，"+v.pitch+"°　严格通过 "+v.hits+" / "+v.n+"。对比 R7U 新增 "+v.new+"、失守 "+v.lost+"。机柜失败 "+v.cab+"，线缆失败 "+v.cable+"，塔身失败 "+v.shaft+"。");
    document.querySelectorAll("[data-lower]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.lower===k)))
 };
 $("pitch8").onclick=e=>{const a=e.target.closest("[data-lower]");if(a)f(a.dataset.lower)};
 f("B8018")
}
function frames(db){
 const v=db.frames.filter(q=>q.kit==="all"&&live.slice(0,8).includes(q.rule));
 return section("frames8","06","OCCLUSION","同一座塔换一副上层支架",
 '<p>40 个高挂载布局各做一对模型，保留同样的主塔、设备、跳线与相机，延长 328 根横担，另加 121 根预留抱杆。比较两个版本的 120 组配对结果。新增表面本身也纳入支架分母。表中同时反映遮挡与支架构成变化。</p>'+
 table(["方案","常规通过","扩展通过","新增 / 失守","支架 G3 变化","设备 G3 变化","线缆 D3 变化"],v.map(q=>[q.rule,pair(q.plain,q.n),pair(q.hard,q.n),pair(q.new,q.lost),sign(q.delta_support),sign(q.delta_device),sign(q.delta_cable)]))+
 '<p class="note">右侧是百分点变化。每对模型只体现一座塔。高挂载变体是主动构造的压力条件，没有按现场频率加权。</p>'+
 (db.common.length?'<h3>只看两版都存在的原表面</h3><p>固定 B8U 的相机和原模型外露点，排除发生变化的横担及新增部件本身。逐条射线复算，单独观察被新增结构挡住的部分。此处的光心观测次数不等同于设备台数。</p>'+
 table(["不变的表面","配对点次","原可见光心观测","新增遮挡","遮挡占比","G3 变化","D3 变化"],db.common.filter(q=>q.rule==="B8U").map(q=>[target[zkeys.indexOf(q.zone)],q.total,q.rays,q.blocked,n(q.blocked_pct,3)+"%",n(q.net_G,3)+" 个百分点",n(q.net_D,3)+" pp"])):"")+
 '<div class="choose6"><label>选择一对模型<select id="pairSite8"></select></label><div class="buttonrow"><button class="light" id="twinTrial8">常规横担 ↗</button><button class="solid" id="frameTrial8">扩展横担 ↗</button></div></div>')
}
function setupPairs(db){
 if(!db.scenes.frame8||!db.scenes.twin8)return;
 const k=$("pairSite8"),list=db.scenes.frame8;
 k.innerHTML=list.map(({config:q},i)=>opt(i,q.id+" · "+sorts[q.type]+" · "+({wide:"延长横担",reserve:"预留抱杆",double:"扩展两层"}[q.frame8]))).join("");
 const action=key=>{const i=+k.value;choose(key,"B8U",i);$("trialSide").value="shell24";$("trialMetric").value="macro";G.repeatTrial(key,i,0,"B8U","full")};
 $("twinTrial8").onclick=()=>action("twin8");$("frameTrial8").onclick=()=>action("frame8")
}
function motion(db){
 const title={root:"步长平方根",linear:"步长线性",linear_sync:"线性 + 回正",bounded_mid:"限速 · 全部并行",bounded_fast:"拐点 1.5 m",bounded_slow:"拐点 5 m",bounded_partial:"限速 · 半程并行",bounded_separate:"限速 · 全程串行",bounded_longer:"半程并行 + 慢云台"};
 const item=(k,s)=>db.motion.find(x=>x.plan===k&&x.scenario===s)||{};
 const split=db.split.filter(q=>q.rule==="B8U"&&q.sample==="all");
 const x=db.costs.find(t=>t.dataset==="blind8"&&t.rule==="B8U"&&t.reference==="MixU");
 const u=f0(db,"blind8","B8U"),r=f0(db,"blind8","R7U");
 const b=oneOf(db,"blind8","B8U","R7U");
 return section("motion7","07","ENERGY","节省来自哪里，代价又在哪里？",
 '<div class="kpis ranks6">'+card("采集段相对 A* 节电",sub(100-u.cost_hi,100-u.cost_lo),"两种主模型各自取均值",true)+
 card("和 MixU 共同通过",x?x.common+" 组":"—",x?"以 MixU 为分母再省 "+sub(x.paired_saving_sqrt,x.paired_saving_linear):"")+
 card("对比 R7U 的耗电上端",sign(u.cost_hi-r.cost_hi)+" pp","严格新增 "+b.gain+"，失守 "+b.lost+" 组")+'</div>'+
 '<p>模型从标心完成算到最后一次静止曝光。A* 作为各自运动假设的 100%。下面将节省拆成三项，单位是 A* 的百分点。正数表示节省，负数表示增加。</p>'+
 table(["比较对象","步长假设","减少停点","移动","同点追加","净节省"],split.map(t=>[tag(t.reference),t.q===1?"线性":"平方根",sign(t.fixed_pp),sign(t.travel_pp),sign(t.extra_pp),sign(t.net_pp)]))+
 '<h3>云台需要等多久？</h3>'+
 table(["情景","MixU 原序","R7U 原序","B8U 原序","B8U 交替","B8U 优化","F8U 原序"],Object.entries(title).map(([v,label])=>{
   const a=item("B8U",v);return [label,pc(item("MixU",v).scheduled),pc(item("R7U",v).scheduled),pc(a.scheduled),pc(a.alternating),pc(a.optimized),pc(item("F8U",v).scheduled)]
 }))+
 '<h3>补充组 C8U · 240 组</h3>'+
 table(["情景","原序","交替先拍","优化次序","原序最高单次"],db.motionC.filter(q=>q.plan==="C8U"&&["root","linear","bounded_mid","bounded_partial","bounded_separate","bounded_longer"].includes(q.scenario)).map(q=>[title[q.scenario],pc(q.scheduled),pc(q.alternating),pc(q.optimized),pc(q.worst)]))+
 '<p>限速情景考虑加减速和垂直运动。原序先拍浅俯角再拍陡俯角，交替在相邻双拍站交换次序，优化列通过动态规划计算等待最短的同站先后顺序。三列保持完全相同的光心和取景角，均为停稳曝光。</p>'+
 (db.sequence.length?'<details><summary>只允许一种重复拍摄顺序时的压力结果</summary><p>在验证布局上，从 16 种四站周期中挑选两种输入模式、九种情景里最高平均耗电最小的顺序。选出 DUDU，即同站双拍的浅俯与深俯交替先拍。它降低等待受限时的损失，也会多用一部分上行调角时间。</p>'+
 table(["B8U 场景","固定交替","最优次序","耗电上端个例","高于 85%"],db.sequence.filter(q=>q.plan==="B8U").map(q=>[title[q.scenario],pc(q.fixed),pc(q.ideal),pc(q.peak),q.above85]))+'</details>':"")+
 note("主模型的跨度反映步长假设，情景列展示等待时间可能造成的偏差。没有把起飞到标心、返程、风和电池老化计入主估计。模型尚未用真实耗电校准。",true))
}
function size(db){
 return section("size7","08","DIMENSIONS","覆盖更高，尺寸也会更准吗？",
 '<div class="choose6"><label>场景<select id="sizeGroup8"><option value="all">首测 100 座</option><option value="confirm8" selected>补充 80 座</option><option value="BlockR">BlockR</option><option value="5406">5406</option></select></label><label>散热结构的匹配假设<select id="fin7"><option value="all">可以匹配鳍片点</option><option value="no_fin_matches">鳍片只遮挡，无法匹配</option></select></label><label>设备类别<select id="kind7"><option value="all">所有矩形设备</option><option value="panel">长板</option><option value="radio">射频箱体</option></select></label></div>'+
 '<div id="sizeTable7"></div><div id="change7"></div>'+
 '<p>每台设备另取 640 个表面候选点，给定相机姿态和理想点对应，加入 0.75 像素投影噪声后交会，独立拟合有向外包框。统计三条边中绝对误差最大的那一条。每个扰动都重新计次。未复原计入未达标。</p>'+
 (db.relation.length?'<h3>同一座塔，设备 D3 变好，尺寸是否也变好？</h3><p>把新旧航线的设备 D3 差与 20 mm 达标率之差按塔取均值，再按独立布局算 Spearman 秩相关。C8 两个分支用补充组 80 座，其余各行用首测 100 座。这里采用含鳍片匹配的假设。方向一致率只在两项均发生变化的工况中计算。</p>'+
 table(["规则","相对","秩相关","非平局工况","同方向","D3 提高但尺寸退步"],db.relation.concat(db.newrelation.filter(q=>q.rule.startsWith("C8"))).filter(q=>q.condition==="all"&&q.subset==="all"&&q.proxy==="D_device").map(q=>[q.rule,q.control,n(q.rho_changes_20,3),q.non_ties,pc(q.direction_agreement),q.up_proxy_down_fit]))+
 '<p class="note">拟合试验假定相机姿态正确、特征具有理想对应。没有真实 3DGS 作为验证标签，因此这项相关性只解释尺寸拟合。</p>':"")+
 note("射频箱体的 20 mm 结果对鳍片能否匹配很敏感。单看七区表现不能直接推出尺寸合格率，也无法保证真实 3DGS 质量。",true))
}
function dimensions(db){
 function render(){
    const cond=$("fin7").value,kind=$("kind7").value;
    const part=$("sizeGroup8").value,trial=part==="all"?"blind8":part==="confirm8"?"confirm8":"original8",series=db.sizes.filter(q=>q.dataset===trial&&(trial!=="original8"||q.part===part)&&q.kind===kind&&q.condition===cond);if(!series.length){$("sizeTable7").innerHTML=note("本组尺寸复核尚未汇总。");$("change7").innerHTML="";return}
    $("sizeTable7").innerHTML=table(["规则","台次","复原","中位误差","P95","≤ 20 mm","≤ 50 mm"],series.sort((a,b)=>b.rate20-a.rate20).map(q=>[tag(q.rule),q.n,q.recovered,n(q.med,2)+" mm",n(q.p95,2)+" mm",pc(q.rate20),pc(q.rate50)]));
    const key=part==="confirm8"?"C8U":"B8U",q=db.sizepairs.find(v=>v.dataset===trial&&v.condition===cond&&v.rule===key);
    $("change7").innerHTML=trial!=="original8"&&kind==="all"&&q?note(key+" 对 MixU 的 20 mm 配对结果，新增 "+q.improved+" 台次，失守 "+q.lost+" 台次。每座塔等权时差值为 "+sign(q.pp_by_site)+" 个百分点，按塔重抽样的 95% 区间为 ["+n(q.lo95,2)+"，"+n(q.hi95,2)+"]。"):""
 }
 $("sizeGroup8").onchange=$("fin7").onchange=$("kind7").onchange=render;render()
}
function checks(db){
 const keys=["MixU","R7U","B8U","B8K","F8U","F8K"];
 let body='<p>按塔型分层抽取 30 个盲测布局，固定姿态和边界候选，重新抽取每区 4,096 个独立面积样本。表中外露探针保持 2,048 个。重算翻转的工况都保留。</p>';
 body+=table(["规则","原 2,048 点","新 4,096 点","新增 / 失守","判定一致","支架 G3 变化 P95"],db.repeat.filter(q=>q.probes===2048).map(q=>[q.rule,pair(q.before,q.n),pair(q.after,q.n),pair(q.new,q.lost),pc(q.consistency),n(q.p95_support,2)+" pp"]));
 body+='<h3>改变质量门槛后，结论还成立吗？</h3><p>全体新盲测布局。一起调整七区计算和塔身 D3 的百分比门槛，设备边界和共视条件固定。正式判定仍为 80% 与 60%。</p>'+
 table(["G3 / D3",...keys],[-5,-2,-1,0,1,2,5].map(d=>{
   const f=k=>db.gate.find(q=>q.rule===k&&q.delta===d);return [(80+d)+"% / "+(60+d)+"%",...keys.map(k=>f(k)?pair(f(k).passing,f(k).n):"—")]
 }));
 body+='<h3>补充组唯一失守的机柜案例</h3><p>在 N8-A4-02 第 3 组，MixU 的机柜 G3 为 80.01%，C8U 为 79.70%。固定相机与所有几何，另抽 12 批机柜表面样本，每批 8,192 点。比较外露探针的数量，观察临界判定如何改变。</p>'+
 table(["规则","外露探针","机柜达标批次","汇总 G3","单批最低","单批最高","对 MixU 差值"],db.cabinet.filter(q=>["MixU","B8U","C8U","F8K"].includes(q.rule)).map(q=>[q.rule,q.probes,pair(q.passed,q.draws),n(q.pooled,2)+"%",n(q.min_G,2)+"%",n(q.max_G,2)+"%",sign(q.net_vs_mix)+" pp"]))+
 '<p class="note">C8U 在门槛两侧都有可能，局部余量持续低于 MixU。复核不改变首轮正式判定，12 次重抽样都来自同一个几何工况。</p>';
 body+='<h3>从具体反例回到三维模型</h3><div class="choose6"><label>当前方案<select id="errKey8">'+["C8U","C8K","B8U","B8K","F8U","F8K"].map(k=>opt(k,k)).join("")+'</select></label><label>对照<select id="errBase8"><option>MixU</option><option>R7U</option></select></label></div><div id="errTable8"></div>';
 return section("repeat8","09","SENSITIVITY","把抽样波动和真实失守分开",body)
}
function errorList(db){
 function render(){
   const k=$("errKey8").value,old=$("errBase8").value;
   const errors=db.errors.filter(t=>t.rule===k&&t.control===old&&t.dataset in db.scenes);
   const names0={ground:"站坪",cabinet:"机柜",shaft:"塔身",device:"设备",support:"支架",cable:"线缆",crown:"塔顶",graph:"共视",box:"设备边界",bands:"塔身八段",order:"圈序"};
   const reason=x=>String(x||"").split("|").map(t=>names0[t]||t).join("、");
   $("errTable8").innerHTML=errors.length?'<p>逐组展示对照已通过、当前方案未通过的条件。两组高挂载模型使用同一批塔，请分别解释。</p>'+
     '<div class="deficits8">'+table(["组别","工况","标心读数","原因","七区余量","复算"],errors.map((t,i)=>[names[t.dataset],t.case,n(t.T)+" m",reason(t.reason),sign(t.margin)+" pp",'<button class="text-btn" data-lapse="'+i+'">查看 ↗</button>']))+'</div>':note("相应模拟组中未检出此类失守。");
   $("errTable8").onclick=e=>{
      const a=e.target.closest("[data-lapse]");if(!a)return;
      const entry=errors[+a.dataset.lapse],ix=db.scenes[entry.dataset].findIndex(t=>t.config.id===entry.site);
      choose(entry.dataset,entry.rule,ix);$("trialSide").value="shell24";$("trialMetric").value="macro";G.repeatTrial(entry.dataset,ix,(+entry.case.split("-").at(-1))-1,k,"full")
   };
 }
 $("errBase8").onchange=$("errKey8").onchange=render;render()
}
G.meterReport=(db,A)=>{
 if(activeDB)return;activeDB=db;
 header(db,A);
 $("research").innerHTML=confirmation(db)+transfer(db)+comparison(db)+replay(db)+dispatch(db)+low(db)+frames(db)+motion(db)+size(db)+checks(db);
 renderComparison(db);presetReplay(db);G.mountCloud8(db);runSimulator(db,A);jumpNew(db);renderFleet(db);showLow(db);setupPairs(db);dimensions(db);errorList(db)
};
G.saveResults=()=>csv("TowerOrbit_R8",activeDB.summary);
G.auditReport=(db,A,current)=>{
 const rows0=db.sub.filter(q=>q.dataset==="blind8"&&q.condition==="family"&&q.rule==="B8U");
 $("auditPage").innerHTML=section("scale7","01","SURFACE","外形面积与遮挡分开计算",
 '<p>按功能区分别抽取等面积样本。螺栓、散热片、抱杆和雨棚都保留在三角网格中。对间隙不超过 20 mm 的规则散热阵列，合并内槽的重复权重，保留实际外缘。命中点仍在真实表面。按面积加权使构件编号的拆分无法直接提高权重。</p>'+
 '<p>独立探针在塔外 6 到 22 m 的范围检查外露面，入射余弦绝对值至少 0.2。外露集合在候选之间固定。主判定采用 2,048 个探针与每区 2,048 个初始样本，样本经外露过滤后形成各区分母。</p>'+
 table(["分区",...target],[["细节目标 / mm",60,40,40,20,20,15,20]]))+
 section("score7","02","GEOMETRY","一张照片如何贡献覆盖？",
 '<p>5280 × 3956 像素，焦距 3713.29 像素。保留内参、畸变和 2% 画框边界。射线不得被挡，入射余弦绝对值至少 0.25。G3 需要在表面同一侧至少三个独立光心，且有一对交会角在 10° 到 60°。同站双拍只能贡献一个光心。</p>'+
 '<p>D3 要求最少三个满足约两像素采样的光心，而且有一对满足交会角且估计误差不大于分区目标尺度。每区必须同时满足 G3 ≥ 80%、D3 ≥ 60%。每张图都是共视图节点，跨光心共享至少 8 个外露点且占较少一图可见点的 2% 以上，才形成连接。全图须连通。</p>'+
 '<p>塔身按钢顶真值等分八段，仅评分时可读。严格判定要求每段至少 8 个外露点且 D3 ≥ 60%。每台矩形设备在三轴六端的 20 mm 区带分别抽样，每端至少两个达到 D3 且相距不小于 20 mm 的点。主判定只取本台设备自身外露的候选，每端最多 24 点。</p>')+
 section("input7","03","INPUTS","规划时能知道什么？",
 '<p>通用版只读标心相对起飞点高度 T。已知版另读钢顶高度 H 和一个粗略挂高 h。两种版本都没有设备数量、方位、逐台坐标或 BIM。几何模型用于训练和评价。在真实任务中标心、起飞点、塔基可能处于不同参考面。</p>'+
 '<p>B8U 在 T 低于 44 m 时飞四圈，14、18、20、24 站，第三圈双拍。标心读数达到 44 m 时飞三圈，18、28、28 站，第二圈双拍。底圈相对起飞点 7.5 m。B8K 的额外信息只影响三圈段。F8U 与 F8K 是独立选出的固定四圈对照。</p>'+
 '<p>使用 30 座验证布局与 BlockR 已知反例决定候选，锁定后再运行 100 个新盲测布局、40 对支架变体、30 座高塔及 5406。C8 是后续的追加检验，单独使用 80 座新塔。已知误差约为 H ±1 m 和 h ±3 m。额外站点压力测试将偏心扩展至 1.35 m。</p>'+
 table(["B8U · 结构","独立布局","严格通过","三次全过","平均能耗上端"],rows0.map(q=>[sorts[q.value],q.sites,pair(q.protected,q.cases),pair(q.whole,q.sites),pc(q.high)]))+
 note("这是离线的几何与相对耗电实验。缺少现场障碍物、飞控与电池校准、真实影像重建验证。导出的相机坐标只适合复算。",true))
};
})(globalThis);
