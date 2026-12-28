/* Local-coordinate point evidence from the complete archived ray tests. */
(function(G){
"use strict";
const el=id=>document.getElementById(id);
const fmt=(x,d=1)=>Number(x).toFixed(d),pct=x=>fmt(x,2)+"%";
const colors=["#66909b","#f6be68","#4ef2bd","#ff7b62"];
const labels=["都达标","都没过","新增恢复","本次失守"];
function vec(s,T=Uint16Array){
 const a=atob(s),b=new Uint8Array(a.length);
 for(let i=0;i<a.length;i++)b[i]=a.charCodeAt(i);
 return new T(b.buffer)
}
function mount(db){
 const raw=db.cloud,root=el("evidence8");
 if(!raw||!root)return;
 const option=(k,t)=>'<option value="'+k+'">'+t+'</option>';
 const choices=raw.policies.map(s=>option(s,s)).join("");
 root.innerHTML='<div class="cloudTitle8"><div><div class="cap">POINT REVIEW</div><h3>换一条航线，哪些支架表面会恢复？</h3></div><div class="buttonrow">'+
    '<button class="light" id="from7to8">R7U → B8U</button><button class="light" id="from8toF">B8U → F8U</button></div></div>'+
    '<div class="cloudSet8"><label>档案工况<select id="cloudCase8">'+raw.cases.map((q,i)=>option(i,q.case+" · 偏心 "+fmt(q.offset,2)+" m")).join("")+'</select></label>'+
    '<label>原方案<select id="left8">'+choices+'</select></label><label>新方案<select id="right8">'+choices+'</select></label>'+
    '<label>指标<select id="measure8"><option value="3">G3　几何</option><option value="4">D3　细节</option></select></label></div>'+
    '<div class="cloudBody8"><div class="orb8"><div class="orbTop8"><b id="cloudTag8"></b><button class="text-btn" id="restorePose8">复位 ↺</button></div>'+
    '<canvas id="cloudCanvas8" role="img" aria-label="支架表面点的旋转投影，点击查看独立光心数和覆盖状态"></canvas>'+
    '<div class="keys8" id="keys8">'+labels.map((v,j)=>'<button data-slot="'+j+'" aria-pressed="true"><i style="background:'+colors[j]+'"></i>'+v+' <span></span></button>').join("")+'</div>'+
    '<div class="orbitHint8">拖动旋转 · 选择采样点 · 点图例筛选</div></div>'+
    '<div class="cloudSide8"><div id="cloudScore8"></div><div id="point8" aria-live="polite"></div>'+
    '<label>放大局部<input type="range" id="zoomCloud8" min="1" max="2.5" step=".05" value="1"></label>'+
    '<label class="check"><input type="checkbox" id="ghost8" checked>显示背景设备与塔材</label></div></div>'+
    '<p class="note">每个彩点都是 BIM 的一个支架外露面积样本，灰点来自设备和塔材表面。界面保留到毫米，覆盖使用原始双精度坐标计算。光心数只计未被挡且入画的独立中心，几何达标还要求同侧与合适的交会角。图中各色可单独隐藏。示例只供诊断，全体 72 个工况均可选择。</p>';
 el("left8").value="B8U";el("right8").value="F8U";
 el("cloudCase8").value=String(Math.max(0,raw.cases.findIndex(q=>q.case==="BlockR_N02")));
 const cv=el("cloudCanvas8"),g=cv.getContext("2d"),keys=Array.from(el("keys8").querySelectorAll("[data-slot]"));
 const cache=new Map(),shown=[true,true,true,true];
 let theta=-.63,alpha=.12,zoom=1,drag=null,case0,b,a,draw,p3,ct,index,st0,st1,level,kind,marks,money,selected=-1;
 function setVisibility(){
   keys.forEach((n,i)=>n.setAttribute("aria-pressed",String(shown[i])))
 }
 function review(){
    const i=selected;if(i<0){el("point8").textContent="点选支架样本查看观测。";return}
    let msg;
    const ready=(v)=>level<=(v&7),possible=v=>level<=((v>>3)&7);
    if(!ready(st1[i]))msg=possible(st1[i])?"固定光心、放开画框后可以达标。":"固定光心、放开画框后仍受位置、入射角或遮挡限制。";
    else msg=ready(st0[i])?"两条航线均支持这个点。":"更换航线后这个点恢复达标。";
    const box=el("point8");box.innerHTML='<span>当前表面 · '+labels[kind[i]]+'</span><b></b><div>塔基上方 '+fmt(p3[3*i+2]/1000,2)+' m</div><div>独立可见光心　'+(st0[i]>>6)+' → '+(st1[i]>>6)+'</div><p>'+msg+'</p>';
    box.querySelector("b").textContent=draw.names[index[i]]
 }
 function render(){
   if(!draw||!cv.clientWidth)return;
   let w=cv.clientWidth,h=cv.clientHeight,dpr=Math.min(2.5,window.devicePixelRatio||1);
   cv.width=Math.round(dpr*w);cv.height=Math.round(dpr*h);g.setTransform(dpr,0,0,dpr,0,0);
   const co=Math.cos(theta),si=Math.sin(theta),c=Math.cos(alpha),s=Math.sin(alpha),scale=Math.min((w-56)/8.4,(h-42)/(draw.zhi-draw.zlo+1))*zoom;
   let middle=(draw.zlo+draw.zhi)/2;
   const project=(ps,i)=>{
     let x=ps[3*i]*.001,y=ps[3*i+1]*.001,z=ps[3*i+2]*.001-middle;
     const y1=-x*si+y*co;return [w*.48+(co*x+si*y)*scale,h*.5-(c*z-s*y1)*scale,c*y1+s*z]
   };
   const cent=[0,0,middle*1000],cp=project(cent,0);
   g.fillStyle="#8babb5";g.font="11px sans-serif";g.textAlign="right";g.lineWidth=.65;
   for(let l=Math.ceil(draw.zlo/2)*2;l<draw.zhi+1;l+=2){
      const a=project([0,0,l*1000],0);if(a[1]<9||a[1]>h-12)continue;
      g.strokeStyle="#204652";g.beginPath();g.moveTo(11,a[1]);g.lineTo(w-48,a[1]);g.stroke();g.fillText(l+" m",w-6,a[1]+4)
   }
   g.save();g.beginPath();g.rect(0,0,w-45,h);g.clip();
   if(el("ghost8").checked){
      g.fillStyle="#58727c99";for(let i=0;i<ct.length/3;i++){let v=project(ct,i);g.fillRect(v[0],v[1],1.65,1.65)}
   }
   marks=[];
   for(let i=0;i<draw.n;i++){
     const cat=kind[i];if(!shown[cat])continue;
     const m=project(p3,i);if(m[0]<-3||m[0]>w-42||m[1]<-3||m[1]>h+3)continue;
     marks.push([i,m[0],m[1],m[2],cat])
   }
   marks.sort((x,y)=>x[4]-y[4]||x[3]-y[3]);
   for(const [i,x,y,z,cat] of marks){
      const r=cat===0?1.5:cat===1?2:3;
      g.globalAlpha=cat===0?.56:cat===1?.85:1;g.beginPath();g.arc(x,y,r,0,2*Math.PI);
      g.fillStyle=colors[cat];g.fill();
   }
   g.globalAlpha=1;
   if(selected>=0&&shown[kind[selected]]){
     const a=project(p3,selected);g.beginPath();g.arc(a[0],a[1],8.2,0,Math.PI*2);
     g.strokeStyle="#f1ffff";g.lineWidth=1.6;g.stroke();g.fillStyle="#fff";g.fillRect(a[0]-1,a[1]-1,2,2)
   }
   g.restore()
 }
 function populate(){
   case0=raw.cases[+el("cloudCase8").value];const code=case0.draw;
   draw=raw.draws[code];
   if(!cache.has(code))cache.set(code,[vec(draw.coordinates,Int32Array),vec(draw.context,Int32Array),vec(draw.indices)]);
   [p3,ct,index]=cache.get(code);
   const names=raw.policies,before=el("left8").value,after=el("right8").value;
   a=case0.flight[names.indexOf(before)];b=case0.flight[names.indexOf(after)];st0=vec(a.code);st1=vec(b.code);
   level=+el("measure8").value;const label=level===3?"G":"D";
   const bins=[0,0,0,0];kind=new Uint8Array(draw.n);
   for(let i=0;i<draw.n;i++){
     const l=(st0[i]&7)>=level,r=(st1[i]&7)>=level;
     kind[i]=l?(r?0:3):(r?2:1);bins[kind[i]]++
   }
   keys.forEach((k,i)=>k.querySelector("span").textContent=bins[i]);
   const floor=level===3?80:60;
   el("cloudTag8").textContent=case0.case+"　·　T "+fmt(case0.T,1)+" m";
   el("cloudScore8").innerHTML='<span>支架 '+label+'3　·　门槛 '+floor+'%</span><div>'+[a,b].map((r,i)=>'<span>'+(i?after:before)+'<b class="'+(r[label]>=floor?"ok":"miss")+'">'+pct(r[label])+'</b><small>全站'+(r.full?"通过":"未过")+'</small></span>').join("")+'</div>'+
      '<p>共 '+draw.n+' 个表面点。新恢复 '+bins[2]+' 个，同时失去 '+bins[3]+' 个。</p>';
   selected=kind.indexOf(2);if(selected<0)selected=kind.indexOf(3);if(selected<0)selected=kind.indexOf(1);
   shown.fill(true);setVisibility();review();render()
 }
 function reset(){theta=-.63;alpha=.12;zoom=1;el("zoomCloud8").value=1;shown.fill(true);setVisibility();render()}
 for(const k of ["cloudCase8","left8","right8","measure8"])el(k).onchange=populate;
 el("restorePose8").onclick=reset;
 el("zoomCloud8").oninput=e=>{zoom=+e.target.value;render()};el("ghost8").onchange=render;
 el("from7to8").onclick=()=>{el("left8").value="R7U";el("right8").value="B8U";populate()};
 el("from8toF").onclick=()=>{el("left8").value="B8U";el("right8").value="F8U";populate()};
 keys.forEach((k,i)=>k.onclick=()=>{shown[i]=!shown[i];if(!shown.some(Boolean))shown.fill(true);setVisibility();render()});
 cv.onpointerdown=e=>{drag=[e.clientX,e.clientY,theta,alpha];cv.setPointerCapture(e.pointerId)};
 cv.onpointermove=e=>{
   if(!drag)return;
   theta=drag[2]+(e.clientX-drag[0])*.012;alpha=Math.max(-1.32,Math.min(1.32,drag[3]-(e.clientY-drag[1])*.009));render()
 };
 cv.onpointerup=e=>{
   if(!drag)return;
   if(Math.hypot(e.clientX-drag[0],e.clientY-drag[1])<6){
      const r=cv.getBoundingClientRect();let best=16;
      for(const [i,x,y] of marks){
        const d=Math.hypot(x+r.x-e.clientX,y+r.y-e.clientY);
        if(d<best){selected=i;best=d}
      }
      review();render()
   }
   drag=null
 };
 cv.onpointercancel=()=>{drag=null};
 if("ResizeObserver" in G)new ResizeObserver(render).observe(cv);
 else G.addEventListener("resize",render);
 populate()
}
G.mountCloud8=mount
})(globalThis);
