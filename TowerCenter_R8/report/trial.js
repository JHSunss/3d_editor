'use strict';
const $=k=>document.getElementById(k),local=payload.local,bank=payload.cases,answers=new Map();
let index=0,form=0,zoom=0,hover=0,pics=[],seq=0,submitted=false;
const item=()=>bank[index],slot=()=>answers.get(index),version=z=>local?'r8b':(z.fold===form?'r7':'r8b');
const menu=()=>item().menus[version(item())],known=()=>submitted&&!!slot(),name=v=>v==='r7'?'R7':'R8-B';
const f=(v,n=2)=>Number(v).toFixed(n),metres=v=>v==null?'—':v>=1?f(v)+' 米':f(v*100,1)+' 厘米';
const trialText=(k,s)=>$(k).textContent=s;
function polygon(b){
 const a=b.theta-Math.PI/2-Math.PI/b.n,r=b.side/(2*Math.sin(Math.PI/b.n));
 return Array.from({length:b.n},(_,j)=>[b.u+r*Math.cos(a+j*2*Math.PI/b.n),b.v+r*Math.sin(a+j*2*Math.PI/b.n)])
}
function paint(cv,level,single){
 const ctx=cv.getContext('2d'),w=cv.width,h=cv.height,im=pics[level];ctx.clearRect(0,0,w,h);
 if(!im?.complete||!im.naturalWidth)return;
 const opts=menu().map((b,j)=>({...b,order:j+1})).filter(x=>+!!x.source===level);
 const active=hover||slot()?.choice||0;
 const box=single||opts.find(b=>b.order===active)||opts[0]||{u:960,v:540,side:370};
 const mag=single?Math.min(18,Math.max(1,570/box.side)):zoom?Math.min(5.2,Math.max(1.6,580/box.side)):1;
 const s=w*mag/1920,cx=Math.max(0,Math.min(1920*s-w,(box.u+.5)*s-w/2)),cy=Math.max(0,Math.min(1080*s-h,(box.v+.5)*s-h/2));
 const rel=([x,y])=>[(x+.5)*s-cx,(y+.5)*s-cy];
 ctx.drawImage(im,-cx,-cy,s*1920,s*1080);
 const unit=single?1:Math.min(2,Math.max(1,650/Math.max(120,cv.clientWidth)));
 const edge=(points,col,dash=false,thick=3)=>{
  ctx.beginPath();points.map(rel).forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();
  ctx.lineJoin='round';ctx.setLineDash(dash?[10*unit,7*unit]:[]);
  ctx.lineWidth=(thick+3)*unit;ctx.strokeStyle='#071c27bf';ctx.stroke();ctx.strokeStyle=col;ctx.lineWidth=thick*unit;ctx.stroke();ctx.setLineDash([])
 };
 const ink=level?'#78c1ff':'#ffbd41';
 if(single){edge(polygon(single),ink,false,3.4);return}
 if($('overlay').checked){
  const other=opts.some(x=>x.order===active);
  for(const q of [...opts.filter(b=>b.order!==active),...opts.filter(b=>b.order===active)]){
   const muted=other&&q.order!==active;
   ctx.globalAlpha=muted?.19:1;
   edge(polygon(q),q.order===active?'#fff194':ink,q.order!==active,q.order===active?5:3);
   ctx.globalAlpha=1;
  }
  const used=[];
  for(const b of opts){
   if(other&&b.order!==active)continue;
   const [ux,uy]=rel([b.u,b.v]),r=17*unit;
   const choices=polygon(b).map(rel).sort((a,b)=>a[1]-b[1]);
   const candidates=[...choices,...Array.from({length:9},(_,i)=>[ux+(i%3-1)*r*2.4,uy+(Math.floor(i/3)-1)*r*2.4])];
   const location=candidates.find(([x,y])=>x>=r+1&&x<w-r-1&&y>=r+1&&y<h-r-1&&!used.some(([a,c])=>Math.hypot(x-a,y-c)<2.2*r));
   if(!location)continue;
   const [x,y]=location;used.push(location);ctx.fillStyle='#102e3b';ctx.lineWidth=2.5*unit;ctx.strokeStyle=ink;
   ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill();ctx.stroke();ctx.fillStyle='white';ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='bold '+Math.round(22*unit)+'px Arial';ctx.fillText(b.order,x,y+1)
  }
 }
 if(!local&&known()&&item().truth?.length){
  const ref=item().truth[level];edge(ref.polygon,'#30f5d1',false,3);
  const [x,y]=rel(ref.center);ctx.beginPath();ctx.arc(x,y,7*unit,0,Math.PI*2);ctx.fillStyle='#30f5d1';ctx.fill();ctx.strokeStyle='#063e4b';ctx.lineWidth=2*unit;ctx.stroke()
 }
}
function repaint(){
 paint($('left'),0,null);paint($('right'),1,null);
 for(const c of $('choices').querySelectorAll('canvas')){
  const b=menu()[+c.dataset.index];paint(c,+!!b.source,b)
 }
}
function choose(n){
 if(submitted||slot()||!pics.every(x=>x.complete&&x.naturalWidth)||n<0||n>menu().length)return;
 const m=menu(),b=m[n-1],has=m.some(v=>v.eligible);
 const record={choice:n,version:version(item()),has,ok:local?null:b?!!b.eligible:!has,
   accepted:!!b?.accepted,hit:!local&&!!b?.eligible&&b.accepted&&b.error!=null&&b.error<=.5};
 answers.set(index,record);hover=0;refresh()
}
function buttons(){
 const el=$('choices');el.replaceChildren();
 const lock=!!slot()||submitted;
 el.classList.toggle('few',menu().length<4);
 for(const [j,q]of menu().entries()){
  const b=document.createElement('button');b.className='option';b.dataset.choice=j+1;
  b.setAttribute('aria-disabled',String(lock));b.classList.toggle('picked',slot()?.choice===j+1);
  b.classList.toggle('clear',!local&&known()&&!!q.eligible);
  b.innerHTML='<canvas width="384" height="216" data-index="'+j+'"></canvas><div class="bar"><b>'+(j+1)+' 号</b><span class="tag '+(q.source?'hi':'')+'">'+(q.source?'上图':'首帧')+' · '+q.n+' 边</span></div>';
  b.onfocus=b.onpointerenter=()=>{hover=j+1;b.classList.add('armed');repaint()};
  b.onblur=b.onpointerleave=()=>{if(hover===j+1)hover=0;b.classList.remove('armed');repaint()};
  b.onclick=()=>choose(j+1);el.append(b)
 }
 const none=document.createElement('button');none.id='none';none.className='skip';none.disabled=lock;
 none.classList.toggle('picked',slot()?.choice===0);none.classList.toggle('clear',known()&&!local&&!menu().some(b=>b.eligible));
 none.innerHTML='<strong>×</strong><b>都不是</b>';none.onclick=()=>choose(0);el.append(none);
}
function table(head,rows){
 const tr=(r,c)=>'<tr>'+r.map(v=>'<'+c+'>'+v+'</'+c+'>').join('')+'</tr>';
 return '<table><thead>'+tr(head,'th')+'</thead><tbody>'+rows.map(r=>tr(r,'td')).join('')+'</tbody></table>'
}
function notes(){
 const z=item(),r=slot(),m=menu(),b=m[(r?.choice||0)-1];
 trialText('step',(index+1)+' / '+bank.length);
 $('progress').style.width=100*answers.size/bank.length+'%';
 const captions=lv=>m.map((b,i)=>+!!b.source===lv?i+1:0).filter(x=>x).join('、')||'无';
 trialText('cap0','候选 '+captions(0));trialText('cap1','高差 '+f(z.rise)+' m　·　候选 '+captions(1));
 trialText('count',local?(r?'已确认':'等待确认'):'已答 '+answers.size+' / '+bank.length);
 trialText('choiceTitle',r?(r.choice?'已选 '+r.choice+' 号':'已选“都不是”'):submitted?'未作答':'候选围框');
 trialText('guide',known()?name(r.version)+'　·　'+z.arm+' / '+z.id+'　·　青绿色为参考几何':(r?'本组已记录':'点选小图即确认'));
 $('unseen').hidden=local||submitted||answers.size===bank.length;
 $('finish').hidden=local||submitted;$('finish').disabled=!answers.size;
 $('save').disabled=!answers.size||(!local&&!submitted);
 for(const e of $('sessionChoice').querySelectorAll('button')){e.disabled=!!answers.size;e.setAttribute('aria-pressed',String(+e.dataset.form===form))}
 for(const e of $('zoom').querySelectorAll('button'))e.setAttribute('aria-pressed',String(+e.dataset.scale===zoom));
 const msg=(t,d,w=false)=>{const panel=$('result');panel.className=w?'warn':'note';panel.replaceChildren();const h=document.createElement('h3'),p=document.createElement('p');h.textContent=t;p.textContent=d;panel.append(h,p)};
 $('localChoice').replaceChildren();
 if(!r&&submitted){msg('已交卷','本组未作答，未计入汇总。');return}
 if(!r){
  if(!m.length)msg('没有可显示的选项','本组暂不提供位置。请选择“都不是”。',true);
  else msg('请核对顶部主腿','用全图辨别位置，再用局部图检查围框是否落在同一层钢架上。');
  return
 }
 if(!local&&!submitted){msg('选择已保存到当前页面',answers.size===bank.length?'已经答完，请交卷。':'可前往下一道未答题。交卷后统一查看结果。');return}
 const pass=local||r.ok,refs=m.map((q,i)=>q.eligible?i+1:0).filter(x=>x);
 const label=local?'':z.kind==='empty'?'目标站点出画。':z.kind==='pole'?'单管塔没有本实验定义的多边形围框。':
    refs.length?'几何合格项为 '+refs.join('、')+' 号。':'没有几何合格项。';
 let result=!b?'未输出坐标。':!b.accepted?'匹配器拒判。':!local&&z.kind==='lattice'?'算法确认，水平误差 '+metres(b.error)+'。':'算法给出了位置。';
 if(!pass&&b?.accepted)result+=' 匹配成功也可能选错结构，不应采用。';
 msg(local?(b?.accepted?'本机计算结果':'未确认位置'):(r.ok?'判断符合几何标准':'判断未通过几何标准'),label+result,!pass||!!b&&(!b.accepted||(!local&&!r.hit)));
 if(b?.accepted){
  $('localChoice').innerHTML=table(['相对首帧 (x, y) 米','相对上图 (x, y) 米','首帧距候选平面估计'],[[f(b.x,3)+', '+f(b.y,3),f(b.x2,3)+', '+f(b.y2,3),f(b.h)+' 米']])
 }
}
function summary(){
 const rows=[];for(const v of ['r7','r8b']){
  const pool=[...answers].filter(([j,r])=>r.version===v);
  const yes=pool.filter(([j,r])=>r.has),none=pool.filter(([j,r])=>!r.has);
  const ratio=(l,key)=>l.length?l.filter(([j,r])=>r[key]).length+' / '+l.length:'—';
  const withTower=pool.filter(([j])=>bank[j].kind==='lattice');
  rows.push([name(v),pool.length,ratio(yes,'ok'),ratio(none,'ok'),ratio(withTower,'hit'),
   pool.filter(([j,r])=>r.choice&&!r.ok&&r.accepted).length,pool.filter(([j,r])=>r.choice&&r.ok&&!r.accepted).length])
 }
 $('summary').hidden=false;trialText('summaryTitle','题本'+(form?'乙':'甲')+'　·　'+answers.size+' 题已答');
 $('tally').innerHTML=table(['方案','已答','有框时选对','无框时跳过','选对且定位通过','误选后输出','选对后拒判'],rows);
 trialText('after','当前只比较你实际看到的题。需要多位首次参加的试选者分别使用甲、乙两套题本，才能在相同图片上核对版本差异。单次结果不代表实飞成功率。')
}
function refresh(){buttons();notes();repaint()}
function navigate(n){
 index=(n+bank.length)%bank.length;hover=0;zoom=0;$('overlay').checked=true;
 const token=++seq;pics=item().images.map(s=>{const im=new Image();im.onload=()=>{if(seq===token)repaint()};im.src=s;return im});
 refresh()
}
function download(){
 if(!local&&!submitted)return;
 const lines=[['form','no','group','source','id','version','choice','origin_m','size','has_option','correct','output','hit','error_m','x_m','y_m']];
 for(const [j,r]of [...answers].sort((a,b)=>a[0]-b[0])){
  const z=bank[j],p=z.menus[r.version],b=p[r.choice-1],ok=b?.accepted;
  lines.push([local?'local':form?'B':'A',j+1,z.section||'local',z.arm,z.id,r.version,r.choice,b?.source??'',p.length,
   local?'':+r.has,local?'':+r.ok,+r.accepted,local||z.kind!=='lattice'?'':+r.hit,ok?b.error??'':'',ok?b.x:'',ok?b.y:''])
 }
 const file=new Blob(['\uFEFF'+lines.map(r=>r.join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'});
 const a=document.createElement('a');a.href=URL.createObjectURL(file);a.download=local?'本机选框.csv':'R8_试选_'+(form?'乙':'甲')+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
$('form').hidden=$('nav').hidden=$('go').hidden=local;
trialText('intro',local?payload.extra.note+' 仅提供相对位置，不含经纬度或飞行指令。':'60 组试选　·　首次作答请只做一个题本。题本在首次选择后锁定。交卷前隐藏版本和答案，可提前交卷。');
trialText('title',local?'本地双高度图对复核':'飞手盲测　/　一次选框');
trialText('scope',local?'这组照片使用本机提供的内参与相对高差，未读取定位标签。页面不会自动判断所选结构是否正确。':'每个题本包含等量的两个版本。相同题号在甲乙题本中使用相同图片，采用互补的候选列表。交卷前不显示版本名称，但选项数量可能透露版本。');
trialText('scope2',local?'预览已经嵌入两张图。分享本文件会同时分享场景信息。':'交卷后可回看参考轮廓。合格围框要求边数一致、参考中心与至少 n−1 个角点可见、角点最佳配对的均方根误差不超过 20 厘米。单管塔、站点出画、没有合格框时应跳过。');
$('sessionChoice').onclick=e=>{if(answers.size||!e.target.hasAttribute('data-form'))return;form=+e.target.dataset.form;refresh()};
$('zoom').onclick=e=>{if(e.target.hasAttribute('data-scale')){zoom=+e.target.dataset.scale;notes();repaint()}};
$('prev').onclick=()=>navigate(index-1);$('next').onclick=()=>navigate(index+1);
$('unseen').onclick=()=>{for(let k=1;k<=bank.length;k++){let j=(index+k)%bank.length;if(!answers.has(j)){navigate(j);break}}};
$('finish').onclick=()=>{if(submitted||!answers.size)return;
 if(answers.size<bank.length&&!confirm('还剩 '+(bank.length-answers.size)+' 题。提前交卷后不能再作答，确认交卷？'))return;
 submitted=true;summary();refresh();$('summary').scrollIntoView({block:'center'})
};
$('reset').onclick=()=>{if(answers.size&&!confirm('清空当前页面的选择记录并重新开始？'))return;
 answers.clear();submitted=false;$('summary').hidden=true;$('tally').replaceChildren();navigate(0)};
$('save').onclick=download;$('overlay').onchange=repaint;new ResizeObserver(repaint).observe($('left'));navigate(0)
