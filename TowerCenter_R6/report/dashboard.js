'use strict';
const $=id=>document.getElementById(id),num=(v,n=2)=>v==null?'—':Number(v).toFixed(n);
const cm=v=>v==null?'—':num(100*v,Math.abs(v)<.1?2:1),pct=(a,n)=>n?num(100*a/n,2)+'%':'—';
const state={batch:'fresh',dz:'2',view:'all',den:'selected',sample:0,algo:'r6',zoom:'close'};
const part=()=>state.batch==='fresh'?db.part:'old';
const dz=()=>Number(state.dz);
const titles={...db.title,all:'四组合计',bim:'BIM 合计',gs:'3DGS 合计'};
const statusName={hit:'通过',wrong:'超差',rejected:'拒判',no_selection:'缺框'};
const reasonName={accepted:'通过全部检查',flow:'全图运动证据不足',no_motion:'无法估计一致的相对运动',geometry:'尺度或几何稳定性不足',exposure:'亮度校正不稳定',evidence:'围框支持不足',rival:'有可能产生明显位置差异的竞争尺度',stability:'各线索或去边复核不一致',coverage:'有支持的边数不足',edges:'边缘方向支持不足',r5_gate:'R5 匹配条件未通过'};
function tabButtons(){
 for(const key of ['batch','dz','view','den','zoom','algo'])for(const b of $(key).querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset.id===state[key]))
}
function table(el,head,rows,key=-1,highlight=-1){
 $(el).innerHTML='<table><thead><tr>'+head.map(h=>'<th>'+h+'</th>').join('')+'</tr></thead><tbody>'+rows.map((r,i)=>'<tr class="'+(i===highlight?'hl':'')+'">'+r.map((s,j)=>'<td class="'+(j===key?'key':'')+'">'+s+'</td>').join('')+'</tr>').join('')+'</tbody></table>'
}
const warn=n=>n?'<span class="warnText">'+n+'</span>':'0';
const total=r=>state.den==='all'?r.total:r.selected,fraction=r=>r.hit+' / '+total(r),percentage=r=>pct(r.hit,total(r));
const get=(version,view=state.view,mode='main',motion=15,source='summary')=>db[source].find(q=>q.part===part()&&q.mode===mode&&q.cm===motion&&q.dz===dz()&&q.version===version&&q.view===view);
const paired=(view=state.view)=>db.paired_summary.find(q=>q.part===part()&&q.mode==='main'&&q.dz===dz()&&q.view===view);
const scope=()=>[state.batch==='fresh'?'新机位':'旧图回归',titles[state.view],'高差 '+dz()+' 米',state.den==='all'?'含首帧缺框':'正确选框后'].join('　/　');
function dashboard(){
 tabButtons();
 const a=get('r5'),b=get('r6'),p=paired(),all=get('r6','all');
 $('scope').textContent=scope()+'。'+(part()==='old'?'旧图参与了方法开发。':'新机位在算法固定后才比对成绩。')+'四组共 '+all.total+' 张首帧，其中 '+all.selected+' 张可选。';
 const chip=(style,label,value,note)=>'<div class="stat '+style+'"><span>'+label+'</span><b>'+value+'</b><small>'+note+'</small></div>';
 $('kpis').innerHTML=chip('old','R5 成功率',percentage(a),fraction(a)+'　拒判 '+a.rejected)+
 chip('r6','R6 成功率',percentage(b),fraction(b)+'　拒判 '+b.rejected)+
 chip('','超差接受次数',a.wrong+' → '+b.wrong,'R6 已接受 '+b.accepted+' 个结果')+
 chip('','R6 水平误差 P90',cm(b.p90)+' cm','R5 为 '+cm(a.p90)+' cm');
 $('headline').className='callout'+(p.meets?'':' warn');
 $('headline').textContent=(p.meets?'满足样本目标。':'本组没有同时满足两项目标。')+'与 R5 同起点比较，R6 '+(p.delta>0?'多成功 '+p.delta+' 次':p.delta===0?'成功数相同':'少成功 '+(-p.delta)+' 次')+'。R5 确认的 '+a.wrong+' 个超差点里，R6 纠正 '+p.wrong_to_hit+' 个，拒判 '+p.wrong_to_reject+' 个。R6 已确认的最大偏差 '+cm(b.maximum)+' 厘米。';
 const groups=['b','f','bim','v','t','gs','all'];
 table('mainTable',['图像来源','可选 / 首图','R5 成功','R5 超差','R6 成功','R6 成功率','R6 拒判','R6 超差','P90 (cm)','最差 (cm)'],groups.map(k=>{
    const r=get('r5',k),s=get('r6',k);
    return [titles[k],s.selected+' / '+s.total,fraction(r),warn(r.wrong),fraction(s),percentage(s),s.rejected,warn(s.wrong),cm(s.p90),cm(s.maximum)]
 }),5,groups.indexOf(state.view));
 const sets=[['两版都成功',p.both,'#006958'],['仅 R6 成功',p.gained,'#4dac95'],['仅 R5 成功',p.lost,'#c87834'],['都未成功',total(b)-p.both-p.gained-p.lost,'#a4b6bb']];
 $('paired').innerHTML=sets.map(([label,v,c])=>'<span><i class="dot" style="background:'+c+'"></i>'+label+'<b>'+v+'</b></span>').join('')+
   '<div class="barplot" role="img" aria-label="配对结果">'+sets.map(([label,v,c])=>'<div title="'+label+' '+v+'" style="background:'+c+';width:'+100*v/total(b)+'%"></div>').join('')+'</div>';
 $('pairText').textContent='两版同时给出位置的 '+p.paired_accepted+' 个起点上，水平误差 P90 分别为 '+cm(p.paired_p90_5)+'、'+cm(p.paired_p90_6)+' 厘米。若把容差改为 10 厘米，R5、R6 分别通过 '+a.hit10+' 和 '+b.hit10+' 个。';
 const checks=part()==='old'?[['zero',0,'水平位置不变'],['main',15,'横移 15 cm'],['light',15,'横移 15 cm，改变曝光']]:
  [['extra',5,'横移 5 cm'],['main',15,'横移 15 cm'],['extra',30,'横移 30 cm'],['light',15,'横移 15 cm，改变曝光']];
 $('stressLabel').textContent=scope();
 table('pressure',['条件','R5 成功','R5 超差','R6 成功','成功率','R6 拒判','R6 超差','水平 P90 (cm)','横移估计 P90 (mm)'],checks.map(([m,h,s])=>{
  const r=get('r5',state.view,m,h),q=get('r6',state.view,m,h);
  return [s,r?fraction(r):'—',r?warn(r.wrong):'—',fraction(q),percentage(q),q.rejected,warn(q.wrong),cm(q.p90),num(q.move_error_p90*1000,2)]
 }),4,1);
 const bias=db.reading_error.filter(q=>q.part===part());
 table('bias',['高差读数偏差','2 m 成功','2 m 超差','2 m P90 (cm)','5 m 成功','5 m 超差','5 m P90 (cm)'],[-.25,-.1,-.05,0,.05,.1,.25].map(x=>[(x>0?'+':'')+Math.round(x*100)+' cm',...[2,5].flatMap(z=>{
  const q=bias.find(r=>r.dz===z&&r.delta_reading_m===x);return [q.hit+' / '+q.selected,warn(q.wrong),cm(q.p90)]
 })]),-1,3);
 $('evidenceLabel').textContent=scope()+'　·　横移 15 厘米';
 const line=get('line',state.view,'main',15,'line_summary'),raw=get('raw',state.view,'main',15,'ungated');
 const stages=[['R5 联合匹配',a],['全图横移 + 原单窄带',line],['R6 多线索，关闭拒判',raw],['R6 完整方案',b]];
 table('steps',['步骤','成功','成功率','拒判','超差','水平 P90 (cm)','距离误差 P90 (cm)'],stages.map(([title,r])=>[title,fraction(r),percentage(r),r.rejected,warn(r.wrong),cm(r.p90),cm(r.h_error_p90)]),2,3);
 $('gateImpact').textContent='在正常图像上，拒判规则额外拦下 '+(raw.wrong-b.wrong)+' 个超差点，同时放弃 '+(raw.hit-b.hit)+' 个事后看本可通过的点。'+(!raw.wrong?'本组融合后的原始候选已没有超差，不能把零误判单独归功于拒判。':'');
 let controls=['duplicate','invalid','masked'].map((s,i)=>{
   const rows=db.negative_summary.filter(q=>q.part===part()&&q.view===state.view&&q.scenario===s);
   const r=rows.find(q=>q.version==='r5'),q=rows.find(q=>q.version==='r6');
   return [['重复首帧','同站无关机位','塔顶完全遮挡'][i],q.selected,r?warn(r.invalid_accept):'—',q.rejected,warn(q.invalid_accept)]
 });
 table('negative',['无效输入','可选首帧','R5 错误输出','R6 拒判','R6 错误输出'],controls,3)
}
