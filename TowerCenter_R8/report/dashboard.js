'use strict';
const $=id=>document.getElementById(id),txt=(id,v)=>$(id).textContent=v,html=(id,v)=>$(id).innerHTML=v;
const fmt=(x,n=2)=>x==null?'—':Number(x).toFixed(n);
const pct=(x,n)=>n?fmt(100*x/n)+'%':'—', cm=x=>x==null?'—':fmt(x*100)+' cm';
const err=x=>x==null?'—':x>=1?fmt(x)+' m':cm(x),ratio=(a,b)=>a+' / '+b;
const warn=x=>x?'<b class="bad">'+x+'</b>':x;
const versions={r7:'R7',r8:'R8-A',r8b:'R8-B'},title={b:'BlockR BIM',f:'5406 BIM',v:'LeGS v1',t:'TP1',all:'全部图像',BIM:'BIM 合计','3DGS':'3DGS 合计',A3:'三腿角钢',A4:'四腿角钢',T3:'三腿钢管',T4:'四腿钢管'};
const stages={repeat8:'第二批验证',main:'第一批复盘',z5:'5 米对照',drift:'随机横移',border:'边缘压力',transfer:'合成塔型'};
const details={repeat8:'锁定修正后另抽机位。2 米高差，15 厘米未知横移。两次曝光均正俯，未输入塔高。',main:'初版在这批新机位验收，B 版使用过其中的反例。2 米高差，15 厘米未知横移。',z5:'复用第一批首帧。高差改成 5 米，帧间横移仍为 15 厘米。',drift:'复用第一批首帧。2 米高差，另抽 1.5 至 34 厘米横移。',border:'72 个不同起点，塔顶接近或超出画幅边缘。2 米高差，帧间横移 2 至 32 厘米。',transfer:'96 套新合成格构塔，每套 6 个机位。单管塔另计。B 版看过初版在此组的反例。'};
const config={scenario:'repeat8',group:'all',version:'r8b',angleVersion:'r8b',zoom:'local',case:5,selected:0};
function table(id,head,rows,em=-1){
 const makeRow=(r,tag)=>r.map(v=>'<'+tag+'>'+(v??'—')+'</'+tag+'>').join('');
 html(id,'<table><thead><tr>'+makeRow(head,'th')+'</tr></thead><tbody>'+rows.map((r,i)=>'<tr class="'+(i===em?'em':'')+'">'+makeRow(r,'td')+'</tr>').join('')+'</tbody></table>')
}
function tab(id,m,callback){
 html(id,Object.entries(m).map(([k,v])=>'<button data-k="'+k+'">'+v+'</button>').join(''));
 $(id).onclick=e=>{const t=e.target.closest('button');if(!t)return;config[id]=t.dataset.k;active();callback()}
}
function active(){
 for(const p of ['scenario','angleVersion','version','zoom'])for(const b of $(p).querySelectorAll('button'))b.setAttribute('aria-pressed',String(config[p]===b.dataset.k))
}
const find=(v,group=config.group,which=config.scenario)=>data.summary.find(q=>q.case===which&&q.policy===v&&q.group===group);
const groupKeys=()=>config.scenario==='transfer'?['all','A3','A4','T3','T4']:['all','BIM','3DGS','b','f','v','t'];
function groups(){
 config.group='all';
 html('group',groupKeys().map(k=>'<option value="'+k+'">'+title[k]+'</option>').join(''));dashboard()
}
function dashboard(){
 const a=find('r7'),b=find('r8b'),c=find('r8');
 const delta=data.pair.find(q=>q.case===config.scenario&&q.group===config.group&&q.left==='r7'&&q.right==='r8b');
 txt('condition',title[config.group]+'　·　'+a.total+' 组　/　'+details[config.scenario]);
 const items=[['含超差选项的列表',a.exposed+' → '+b.exposed,'同一批 '+a.total+' 组，逐项试算'],['R8-B 全流程成功',fmt(b.rate)+'%',ratio(b.hit,b.total)+'　·　R7 成功 '+a.hit+' 组'],['平均显示框数',fmt(a.average)+' → '+fmt(b.average),'飞手只确认一次，可全部跳过'],['R8-B 位置误差 P90',cm(b.p90),'R7 为 '+cm(a.p90)+'，只统计已确认']];
 html('kpis',items.map(([label,value,detail],n)=>'<div class="stat '+(n===0?'high':'')+'"><span>'+label+'</span><b>'+value+'</b><small>'+detail+'</small></div>').join(''));
 txt('headline','与 R7 配对后，R8-B 找回 '+delta.won+' 次成功，损失 '+delta.lost+' 次。含超差选项的列表有 '+delta.removed+' 组解除该风险，另有 '+delta.added+' 组新增。这里统计的是可能出现的错误，不代表飞手实际误选率。');
 table('full',['版本','有合格框','模拟成功 / 全部','确认后超差','含超差选项','任意选项最差','首项合格','平均框数'],[a,c,b].map(q=>[
    versions[q.policy],q.eligible,ratio(q.hit,q.total),warn(q.wrong),warn(q.exposed),err(q.worst_button),q.first_eligible,fmt(q.average)]),2);
 const stages=[['两版都成功',delta.both,'#097c6d'],['仅 B 版成功',delta.won,'#357bb2'],['仅 R7 成功',delta.lost,'#cd7127'],['都未成功',a.total-delta.both-delta.won-delta.lost,'#a6bbb9']];
 html('overlap',stages.map(([label,n,color])=>'<span><i class="dot" style="background:'+color+'"></i>'+label+'　<b>'+n+'</b></span>').join(''));
 html('track',stages.filter(r=>r[1]).map(([label,n,color])=>'<span title="'+label+' '+n+'" style="background:'+color+';flex:'+n+'"></span>').join(''));
 txt('explain','B 版有 '+b.empty+' 组不显示选项，另有 '+(b.missing-b.empty)+' 组虽有选项但没有几何合格框。'+b.all_eligible+' 组的全部显示选项均合格且定位通过。');
 txt('splitTitle',config.scenario==='transfer'?'按格构塔类型核对':'按成像来源核对');
 table('breakdown',['来源','组数','R7 成功','R8-B 成功','R7 含超差项','R8-B 含超差项','B 版 P90'],groupKeys().slice(1).map(k=>{
  const x=find('r7',k),y=find('r8b',k);return [title[k],x.total,x.hit,y.hit,warn(x.exposed),warn(y.exposed),cm(y.p90)]
 }),groupKeys().slice(1).indexOf(config.group));
 if(config.scenario==='transfer')txt('controls','单管塔没有本实验定义的主腿围框。144 组中，R7 有 94 组存在可给出坐标的选项，A、B 两版各有 2 组。依然需要人工确认塔型。');
 else if(config.scenario==='repeat8')txt('controls','第二批 A 版和 B 版给出的列表完全相同，未触发附加尺度复核。这一批可以比较整个 R8 流程和 R7，无法单独证明附加规则的收益。');
 else txt('controls','独立的 144 组站点出画场景里，R7 有 103 组至少一个候选能输出坐标，R8-B 为 0。两套 BIM 在此对照中共享 36 个无目标首帧。')
}
function studies(){
 const at=(v,k)=>data.length_ablation.find(r=>r.case==='repeat8'&&r.version===v&&r.limit===k);
 const arr=[...([5,4,3,2].map(k=>['R7 前 '+k+' 项',at('r7',k)])),['R7 同样数量',at('r7','same_count')],['R8-B',at('r8b',4)]];
 table('budget',['列表','平均框数','全流程成功','含超差选项'],arr.map(([n,r])=>[n,fmt(r.mean),r.hit,warn(r.exposed)]),arr.length-1);
 txt('budgetTip','同样数量是逐张截取原列表的前几项。未重新排序。'+arr.at(-2)[1].hit+' 组通过，仍有 '+arr.at(-2)[1].exposed+' 个列表可产生超差位置。');
 const clk=(v,k)=>data.clicks.find(r=>r.case==='repeat8'&&r.policy===v&&r.criterion===k);
 table('clicks',['角点或轮廓要求','R7 成功','R8-B 成功'],[['strict','角点 ≤ 15 cm'],['eligible','角点 ≤ 20 cm'],['loose','角点 ≤ 25 cm'],['overlap','轮廓交并比 ≥ 0.50']].map(([k,label])=>[label,clk('r7',k).hit,clk('r8b',k).hit]),1);
 const near=(v,k,arm='all')=>data.nearby_summary.find(r=>r.policy===v&&r.step===k&&r.arm===arm);
 const n=near('r8b',0);
 table('nearby',['水平扰动上限','图对数','R8-A 成功','R8-B 成功','A 含超差项','B 含超差项','列表改变'],[[1,'2.5 厘米'],[2,'15 厘米'],[3,'50 厘米'],[0,'合计']].map(([k,label])=>{
   const a=near('r8',k),b=near('r8b',k);return [label,a.total,a.hit,b.hit,warn(a.exposed),warn(b.exposed),b.changed]
 }),3);
 txt('nearNote','固定规则后重新渲染，每档还改变机位高度和朝向。共 '+n.changed+' 组列表发生改变。两处位置都来自已知问题，不能当作 '+n.total+' 座新塔。');
 const more=(group,p)=>data.extended_summary.find(r=>r.case===group&&r.arm==='all'&&r.step===0&&r.policy===p);
 table('extended',['新抽样组','图对数','B 版成功','复核后成功','B 含超差项','复核后含超差项','列表改变'],[['ordinary2','常规对照'],['local2','相同锚点周围的扰动']].map(([group,label])=>{
   const a=more(group,'r8b'),b=more(group,'review');return [label,a.total,a.hit,b.hit,warn(a.exposed),warn(b.exposed),b.changed]
 }));
 const timed=k=>data.timing_summary.find(r=>r.part===k);
 txt('timing','本机 i5-13500H 预热后测 24 组，R7 只对首项定位，R8-B 在展示前核对多项。两者耗时中位数为 '+fmt(timed('r7').p50)+' 与 '+fmt(timed('r8b').p50)+' 秒。未计入图传、解码、人工选择与姿态校正。');
 table('earlier',['版本','任务输出','成功 / 864','缺框','拒判','确认超差','P90'],data.shared_replay.filter(q=>q.group==='all').map(q=>[
   versions[q.version]||q.version.toUpperCase(),q.type==='image_equivalent'?'单图像素位置':'双图相对米数',q.hit,q.type==='image_equivalent'?'—':q.missing,q.rejected,warn(q.wrong),cm(q.p90)]),6)
}
function angles(){
 const version=config.angleVersion;
 const builder=([key,label])=>{
   const t=find(version,'all',key);return [label,ratio(t.hit,t.total),warn(t.wrong),t.total-t.accepted,warn(t.exposed),cm(t.p90),err(t.maximum)]
 };
 const head=['条件','成功 / 全部','确认超差','无有效输出','含超差选项','P90','最差'];
 table('angles',head,[['same','同向，校正相对转角'],['relative','反向，只做相对对齐'],['reverse','反向，估计转轴'],['stable','反向，无额外倾斜扰动'],['datum','同向，模拟外部参考'],['world','偏差固定在地面方向']].map(builder),2);
 const same=find(version,'all','same'),opp=find(version,'all','reverse'),world=find(version,'all','world');
 txt('angleTip','1.5° 相机固定偏差下，按几何选对后确认超差从 '+same.wrong+' 次降到 '+opp.wrong+' 次。换成地面方向固定的偏差后还有 '+world.wrong+' 次。反向观测仅作为试验分支。切换版本比较同样校正图像上的列表策略。');
 table('angles2',head,[['sitesame','合成格构塔，同向'],['sitereverse','合成格构塔，反向估轴']].map(builder),1)
}
function sensitivity(){
 const value=+$('bias').value;
 txt('reading',(value>0?'+':'')+value+' cm');
 const values=['main','z5'].map(k=>{
  const s=data.scale.filter(q=>q.case===k);
  const es=s.map(q=>Math.hypot(q.ex*(1+value/100/q.dz)-q.truth_x,q.ey*(1+value/100/q.dz)-q.truth_y)).sort((a,b)=>a-b);
  const rank=(es.length-1)*.9,j=Math.floor(rank),m=es[j]+(rank-j)*(es[j+1]-es[j]);
  return [(k==='main'?'2':'5')+' 米',es.length,cm(m),err(es.at(-1)),warn(es.filter(e=>e>.500000001).length)]
 });
 table('biasRows',['真实高差','原确认数','重算 P90','最大偏差','超过 50 cm'],values);
 txt('biasNote','同样的 '+Math.abs(value)+' 厘米读数偏差，对应 2 米高差的 '+fmt(Math.abs(value)/2,1)+'%，对 5 米高差为 '+fmt(Math.abs(value)/5,1)+'%。这只是尺度误差，不包含相机朝向误差。')
}
$('bias').oninput=sensitivity;$('resetBias').onclick=()=>{$('bias').value=0;sensitivity()};
$('group').onchange=e=>{config.group=e.target.value;dashboard()};
tab('scenario',stages,groups);tab('angleVersion',versions,angles);
function preview(){
 const lab={source:'原始 1080p',jpeg1080:'1080p 再压缩',jpeg720:'720p 再压缩',jpeg540:'540p 再压缩'};
 const p=data.preview,group=$('qualityGroup').value,record=(c,k)=>data.preview_summary.find(r=>r.case===c&&r.policy===k&&r.group===group);
 txt('qualityInfo','第二批 36 个高度与偏移组合各取一个机位，四组成像交叉对照，共 144 组。评估时同时改变两帧。先缩小，再以 JPEG 质量 80 编码，解码后双线性放回标定尺寸。原始文件本身也经过压缩。');
 html('qualityPictures',Object.entries(lab).map(([key,title])=>'<figure><figcaption>'+title+'</figcaption><img alt="'+title+' 细节" src="'+p.images[key]+'"></figure>').join(''));
 txt('qualityCaption','四张局部图取自同一首帧的相同区域。示例为 LeGS v1 / '+p.id+'，不随下表分组切换。');
 table('quality',['输入','R7 成功','B 版成功','B 首项合格','B 含超差项','B 确认后超差','B P90'],Object.entries(lab).map(([key,title])=>{
   const a=record(key,'r7'),b=record(key,'r8b');return [title,ratio(a.hit,a.total),ratio(b.hit,b.total),b.first_eligible,warn(b.exposed),warn(b.wrong),cm(b.p90)]
 }),0);
 const a=record('source','r8b'),b=record('jpeg540','r8b');
 txt('qualityNote','当前组在原始输入上通过 '+a.hit+' 次，540p 对照通过 '+b.hit+' 次。这里改变的是算法实际收到的像素。仅把已计算的结果缩小给飞手查看，不会重算坐标。未模拟特定手机或图传编解码器。');
}
$('qualityGroup').onchange=preview;preview();
