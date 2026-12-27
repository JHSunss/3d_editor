let photos=[],sequence=0,kTrial=.8;
const sample=()=>db.cases[state.sample];
function polygon(b,x,y,s=1){
 const a=b.theta-Math.PI/2-Math.PI/b.n,r=s*b.side/(2*Math.sin(Math.PI/b.n));
 return Array.from({length:b.n},(_,j)=>[x+r*Math.cos(a+2*Math.PI*j/b.n),y+r*Math.sin(a+2*Math.PI*j/b.n)])
}
function drawPic(id,image,gt,xy,sideRatio){
 const canvas=$(id),g=canvas.getContext('2d'),w=canvas.width,h=canvas.height;
 g.clearRect(0,0,w,h);
 if(!image||!image.complete||!image.naturalWidth)return;
 const b=sample().box;
 const mag=state.zoom==='full'?1:Math.max(1.3,Math.min(4.5,590/b.side));
 const t=w/1920*mag;
 const ox=-Math.max(0,Math.min(1920*t-w,(gt[0]+.5)*t-w/2)),oy=-Math.max(0,Math.min(1080*t-h,(gt[1]+.5)*t-h/2));
 const map=p=>[ox+(p[0]+.5)*t,oy+(p[1]+.5)*t];
 g.drawImage(image,ox,oy,1920*t,1080*t);
 const px=Math.max(1,Math.min(1.65,510/canvas.clientWidth));
 const stroke=(path,color,lw,dash=[])=>{
  g.beginPath();path();g.setLineDash(dash);g.strokeStyle='rgba(5,29,44,.81)';g.lineWidth=(lw+3)*px;g.stroke();
  g.strokeStyle=color;g.lineWidth=lw*px;g.stroke();g.setLineDash([])
 };
 if($('lines').checked){
   const pts=polygon(b,xy[0],xy[1],sideRatio).map(map);
   stroke(()=>{pts.forEach((p,i)=>{if(i)g.lineTo(...p);else g.moveTo(...p)});g.closePath()},'#ffda75',2.7,[12*px,7*px]);
   const [x,y]=map(xy),r=13*px;
   stroke(()=>{g.moveTo(x-r,y);g.lineTo(x+r,y);g.moveTo(x,y-r);g.lineTo(x,y+r)},'#ffab27',4.3)
 }
 if($('truth').checked){const [x,y]=map(gt);stroke(()=>g.arc(x,y,18*px,0,Math.PI*2),'#4eeafa',4.2)}
}
function plot(){
 const a=sample(),x=k=>Math.max(0,Math.min(1000,(k-.11)*1000/.879)),y=v=>138-Math.min(1,Math.max(0,v))*131;
 const pts=a.profile.map(q=>x(q[0]).toFixed(2)+','+y(q[1]).toFixed(2)).join(' ');
 const grid=[.2,.4,.6,.8,1].map(v=>'<line x1="0" x2="1000" y1="'+y(v)+'" y2="'+y(v)+'" stroke="#d6e1e0"/>').join('');
 const markers=[[a.old.ratio,'#ae682d'],[a.new.ratio,'#007260'],[kTrial,'#122d41']].map(([v,c],i)=>'<line x1="'+x(v)+'" x2="'+x(v)+'" y1="2" y2="138" stroke="'+c+'" stroke-width="2.4" vector-effect="non-scaling-stroke" '+(i===2?'stroke-dasharray="4 5"':'')+'/>').join('');
 $('curve').innerHTML=grid+'<polygon points="0,138 '+pts+' 1000,138" fill="#afe3d750"/><polyline points="'+pts+'" stroke="#258d78" stroke-width="1.7" vector-effect="non-scaling-stroke" fill="none"/>'+markers+
 [.2,.4,.6,.8,.97].map(k=>'<text x="'+x(k)+'" y="153" text-anchor="middle" font-size="15" fill="#516875">'+k+'</text>').join('')
}
function displayFrames(){
 tabButtons();
 const z=sample(),u=z.old,v=z.new,box=z.box,pp=db.principal,f=db.f;
 const first=[box.u,box.v],t=z.truth[0];
 const k=kTrial,ht=z.dz*k/(1-k);
 const model=state.algo==='r5'?u:v;
 const next=pp.map((p,i)=>p+k*(first[i]-p)-(1-k)*f*(i?model.move_y:model.move_x)/z.dz);
 if(state.algo==='truth'){
    const actual=pp.map((p,i)=>p+z.k*(first[i]-p)+z.truth[1][i]-p-z.k*(z.truth[0][i]-p));
    next.splice(0,2,...actual)
 }
 drawPic('first',photos[0],t,first,1);drawPic('second',photos[1],z.truth[1],next,k);
 $('firstText').textContent='第 '+box.rank+' 个框　·　框心偏差 '+cm(Math.hypot(first[0]-t[0],first[1]-t[1])*z.h/f)+' cm';
 $('secondTitle').textContent='第二帧　/　高差增加 '+z.dz+' m';
 $('secondText').textContent=({r6:'R6 估计',r5:'R5 估计',truth:'参考尺度与横移',manual:'滑动试算'})[state.algo]+'　k = '+num(k,5);
 $('frameInfo').textContent=(z.part==='old'?'旧图回归':'新机位')+'　/　'+db.title[z.arm]+'　/　'+z.id+'　　首帧实际高差 '+num(z.h)+' m，初始水平偏移 '+num(z.r)+' m。';
 const kind=r=>r.status==='wrong'?'<span class="warnText">超差</span>':r.status==='hit'?'<span class="greenText">通过</span>':'拒判';
 table('frameResult',['版本','结论','匹配尺度 k','估计高差 (m)','水平误差 (cm)','横移估计偏差 (mm)'],[['R5',u],['R6',v]].map(([label,r])=>[
  label,kind(r),num(r.ratio,5),num(r.hat_h),r.status==='rejected'?'—':cm(r.error),num(1000*r.move_error,2)
 ]),4,state.algo==='r5'?0:state.algo==='r6'?1:-1);
 $('gate').className='callout'+(v.status==='hit'?'':' warn');
 $('gate').textContent='R6 '+reasonName[v.reason]+'。全图一致角点 '+v.ngood+' 个，围框有 '+v.sides+' / '+box.n+' 条边提供支持，'+v.agree+' / 6 组线索指向相近位置。相距 30 厘米以上的候选与主峰分差为 '+num(v.gap,3)+'。'+
 (v.recovered?'去边复核受到遮挡影响，独立检查通过的边数为 '+v.direct+'。':'')+(v.status==='rejected'?'下方试算值只用于检查，实际未输出位置。':'');
 const e=Math.hypot(...pp.map((p,i)=>(ht*(first[i]-p)-z.h*(t[i]-p))/f));
 $('trial').innerHTML='<span>尺度 <b>'+num(k,5)+'</b></span><span>参考尺度 '+num(z.k,5)+'</span><span>相机到围框 <b>'+num(ht)+' m</b></span><span>水平偏差 <b>'+cm(e)+' cm</b></span>';
 $('ratio').value=String(k);plot()
}
function trial(k){state.algo='manual';kTrial=Math.max(.11,Math.min(.989,k));displayFrames()}
function choose(i){
 state.sample=i;state.algo='r6';state.zoom='close';
 const z=sample(),id=++sequence;kTrial=z.new.ratio;
 $('sample').value=String(i);$('index').textContent=(i+1)+' / '+db.cases.length;
 photos=[z.first,z.upper].map(s=>{const im=new Image();im.onload=()=>{if(id===sequence)displayFrames()};im.src=s;return im});displayFrames()
}
function start(){
 $('sample').innerHTML=db.cases.map((z,i)=>'<option value="'+i+'">'+String(i+1).padStart(2,'0')+'　'+z.title+' · '+db.title[z.arm]+' · '+z.dz+' m</option>').join('');
 for(const k of ['batch','dz','view','den','algo','zoom'])$(k).onclick=e=>{
   const v=e.target.dataset.id;if(!v)return;
   state[k]=v;
   if(k==='algo'){
      const z=sample();kTrial=v==='r6'?z.new.ratio:v==='r5'?z.old.ratio:z.k;displayFrames()
   }else if(k==='zoom')displayFrames();else dashboard()
 };
 $('prev').onclick=()=>choose((state.sample+db.cases.length-1)%db.cases.length);
 $('next').onclick=()=>choose((state.sample+1)%db.cases.length);
 $('sample').onchange=e=>choose(+e.target.value);
 $('ratio').oninput=e=>trial(+e.target.value);
 $('curve').onclick=e=>{const r=$('curve').getBoundingClientRect();trial(.11+.879*(e.clientX-r.left)/r.width)};
 $('truth').onchange=$('lines').onchange=displayFrames;
 for(const el of document.querySelectorAll('.back'))el.onclick=()=>$('start').scrollIntoView();
 dashboard();choose(0);new ResizeObserver(displayFrames).observe($('first'))
}
start()
