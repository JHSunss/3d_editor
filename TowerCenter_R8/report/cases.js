let images=[],ticket=0;
const current=()=>data.examples[config.case],display=()=>current().menus[config.version].map(r=>current().items[r-1]);
const capList=side=>display().map((o,j)=>o.src===side?j+1:0).filter(Boolean).join('、')||'无';
const narr=[
'同一座 BlockR 的高斯图。R3 在此处拒判，R4 的单图位置通过。这次用两个高度再量一次相对偏移。',
'与上一例位置和镜头相同。模型材质和背景不同，单图的线段证据会发生变化。',
'同一个首帧选框，R5 联合匹配的偏差为 1.08 米，R6 利用全图运动后约为 4.77 厘米。',
'参考中心接近首帧下边缘。首帧没有合格框，升高后顶部钢梁更完整。仅选上图的一项即可反推首帧。',
'切换到 R7 的第 2 项，再切到全图。画面角落的三角形与背景同步缩小，却仍能匹配成功。B 版在显示前排除了它。',
'R8-A 把最强的缩放变化当作最近平面，结果偏差 0.80 米。R8-B 检查两次独立主框共同支持的尺度，排除了孤立的小方框。此例参与修正设计。',
'原列表中第一个几何合格的选项被匹配器拒绝。事先试算后，仍然可以从其余选项中确认。',
'一个退步案例。R7 曾有合格框，B 版的筛选使它不再出现。即使框心碰巧很准，也不算满足选框标准。',
'只有在证据较弱时，才会在同一组像素上检查未展示的候选。这里找回了原列表缺少的合格框。',
'塔顶被边缘裁切，仍有误点后超过半米的风险。这个例子说明常规组的零超差不能直接外推。',
'四腿钢管塔出现了与 5406 相同的异常缩放峰。此例也用于 B 版诊断，不能视为该修正的独立验证。',
'这是单管塔。横杆和天线形成的局部图案可以匹配成功，但它不属于本研究定义的承重围框。应选择“都不是”。',
'目标站点已经出画。即使图中存在其他可以配准的结构，也没有应确认的目标。'
];
function imagePanel(cv,k){
 const ctx=cv.getContext('2d'),w=cv.width,h=cv.height,im=images[k];
 ctx.clearRect(0,0,w,h);if(!im||!im.complete||im.naturalWidth===0)return;
 const r=current(),m=display(),ref=r.ref[k],active=m[config.selected];
 const opts=m.map((o,j)=>({...o,index:j})).filter(o=>o.src===k),center=active?.src===k?active:opts[0]||ref;
 const poly=center?.corners||[];
 const span=Math.max(1,...poly.map(t=>Math.hypot(t[0]-center.center[0],t[1]-center.center[1])));
 const mag=config.zoom==='full'||!center?.center?1:Math.max(1.2,Math.min(7,350/span));
 const scale=w/1920*mag;
 const left=Math.max(0,Math.min(w*(mag-1),((center?.center?.[0]??960)+.5)*scale-w/2));
 const top=Math.max(0,Math.min(h*(mag-1),((center?.center?.[1]??540)+.5)*scale-h/2));
 ctx.drawImage(im,-left,-top,w*mag,h*mag);
 const convert=([x,y])=>[(x+.5)*scale-left,(y+.5)*scale-top];
 const unit=Math.max(1,Math.min(2,650/Math.max(120,cv.clientWidth)));
 const polyline=(points,tint,dash,lw)=>{
  ctx.beginPath();ctx.lineJoin='round';points.map(convert).forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();
  ctx.setLineDash(dash?[10*unit,8*unit]:[]);ctx.lineWidth=(lw+3.4)*unit;ctx.strokeStyle='#0e2634ce';ctx.stroke();
  ctx.lineWidth=lw*unit;ctx.strokeStyle=tint;ctx.stroke();ctx.setLineDash([])
 };
 const ink=k?'#71bfff':'#ffc448';
 for(const x of opts.filter(b=>b.index!==config.selected)){
  ctx.globalAlpha=active?.src===k?.36:.86;
  polyline(x.corners,ink,false,2.2);ctx.globalAlpha=1
 }
 if(active?.src===k)polyline(active.corners,active.accepted&&active.err>.5?'#ff784b':ink,false,5);
 if($('refs').checked&&ref?.corners){
  polyline(ref.corners,'#40ffdd',true,3.6);
  const [u,v]=convert(ref.center);ctx.beginPath();ctx.arc(u,v,7*unit,0,2*Math.PI);ctx.lineWidth=2*unit;ctx.strokeStyle='#123745';ctx.fillStyle='#35ffe1';ctx.fill();ctx.stroke();
 }
 if(active?.src===k){
  const [x,y]=convert(active.center);
  ctx.beginPath();ctx.moveTo(x-12*unit,y);ctx.lineTo(x+12*unit,y);ctx.moveTo(x,y-12*unit);ctx.lineTo(x,y+12*unit);
  ctx.strokeStyle='#092533';ctx.lineWidth=7*unit;ctx.stroke();ctx.strokeStyle='#ffffed';ctx.lineWidth=3.2*unit;ctx.stroke()
 }
}
function repaint(){
 imagePanel($('first'),0);imagePanel($('upper'),1)
}
function showDecision(){
 const r=current(),m=display(),q=m[config.selected];
 txt('low','候选 '+capList(0));txt('high','高差 2 m　·　候选 '+capList(1));
 txt('held',r.target?'真实位置仅用于评分':'无适用的承重围框');
 html('options',m.map((b,j)=>'<button data-index="'+j+'" aria-pressed="'+(config.selected===j)+'"><b>'+(j+1)+' 号</b><span>'+(b.src?'上图':'首帧')+' · '+b.n+' 边</span></button>').join(''));
 const explain=(q?.ok?'所选轮廓合格。':'所选轮廓不合格。')+(!q?.accepted?'匹配器拒判。':r.target?'确认后误差 '+err(q.err)+'。 相对首帧为 ('+fmt(q.est[0],3)+', '+fmt(q.est[1],3)+') 米。':'匹配器返回位置，但没有有效目标，不能采用。');
 txt('outcome',q?explain:'该版本没有给出可用选项。请保留人工核查。');
 $('outcome').className=q?.ok&&q.accepted&&q.err<=.5?'note':'warn';
 $('tableChoices').hidden=!m.length;
 table('tableChoices',['编号','来自','几何合格','定位器','相对背景收缩量','水平误差'],m.map((b,i)=>[i+1,b.src?'上图':'首帧',b.ok?'是':'否',b.accepted?'确认':'拒判',b.rho?fmt(b.rho)+' 倍':'—',b.err!=null&&b.err>.5?warn(err(b.err)):err(b.err)]),config.selected);
 txt('review',narr[config.case]);repaint()
}
function caseView(k){
 config.case=(k+data.examples.length)%data.examples.length;
 config.selected=0;const id=++ticket,z=current();$('pick').value=String(config.case);
 html('caption','<b>'+(title[z.arm]||z.arm)+'　/　'+z.id+'</b><span class="sub">'+
  (z.target?'参考面高差 '+fmt(z.h)+' 米　·　水平偏移 '+fmt(z.offset)+' 米':'不适用样例')+'</span>');
 images=z.images.map(s=>{const im=new Image();im.onload=()=>{if(id===ticket)repaint()};im.src=s;return im});
 showDecision()
}
tab('version',versions,()=>{config.selected=0;showDecision()});
tab('zoom',{local:'局部图',full:'全图'},repaint);
html('pick',data.examples.map((e,j)=>'<option value="'+j+'">'+String(j+1).padStart(2,'0')+'　'+e.title+'</option>').join(''));
$('pick').onchange=e=>caseView(+e.target.value);$('prev').onclick=()=>caseView(config.case-1);$('next').onclick=()=>caseView(config.case+1);
$('refs').onchange=repaint;
$('options').onclick=e=>{let b=e.target.closest('button');if(!b)return;config.selected=+b.dataset.index;showDecision();$('options').querySelector('[data-index="'+config.selected+'"]').focus({preventScroll:true})};
new ResizeObserver(repaint).observe($('first'));
groups();active();caseView(config.case);studies();angles();sensitivity()
