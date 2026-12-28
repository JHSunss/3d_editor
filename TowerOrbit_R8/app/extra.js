/* Diagram of actual computed stations. The mechanical illustration is never used for scoring. */
(function(G){
"use strict";
const $=k=>document.getElementById(k),fmt=v=>Number(v).toFixed(1),pct=v=>fmt(v)+"%";
const AIR=["#8dd0f6","#efb96b","#65dfbd","#85d4d0","#81bcd6"];
function displayPath(db,A){
 const national=["S01","S04","S09","S06"].map(k=>A.preset(k));
 let index=0,policy="C8U",point=0,spin=32,hold=null;
 const buf=new Map(),timeline=$("pathStop"),canvas=$("flight7");
 function draw(){
   const w=590,h=378;
   canvas.width=w*2;canvas.height=h*2;
   let ctx=canvas.getContext("2d");ctx.scale(2,2);
   const config=national[index];
   if(!buf.has(config.id))buf.set(config.id,A.create(config));
   const s=buf.get(config.id),pose=A.scenario(s),k=db.policies.find(q=>q.id===policy);
   const r=A.scheduled(k,A.observation(pose.T,k.mode==="K"?{H:config.H,h:2*Math.round(s.nominalCenter/2)}:null));
   const bundle=A.stations(r,pose),e=A.cost(r);
   let i=Math.min(point,bundle.stops.length-1);point=i;
   const node=bundle.stops[i],az=A.DEG*spin,elev=17*A.DEG,si=Math.sin(az),co=Math.cos(az);
   const xy=p=>p[0]*co+p[1]*si,depth=p=>-p[0]*si+p[1]*co;
   const R=Math.max(...bundle.stops.map(v=>v.radius)),maxZ=Math.max(s.top,...bundle.stops.map(v=>v.center[2]));
   const cy=Math.cos(elev),sy=Math.sin(elev),sc=Math.min((w-85)/(R*2.35),(h-20)/(cy*maxZ+2*R*sy+4));
   const axis=p=>[w*.49+sc*xy(p),h-15-sc*(cy*p[2]+sy*(R+depth(p)))];
   function line(a,b,color,lw=1){
     const u=axis(a),v=axis(b);ctx.beginPath();ctx.moveTo(...u);ctx.lineTo(...v);
     ctx.lineWidth=lw;ctx.strokeStyle=color;ctx.stroke()
   }
   function ball(p,size,color,border="",lw=1){
     const q=axis(p);ctx.beginPath();ctx.arc(q[0],q[1],size,0,A.TAU);ctx.fillStyle=color;ctx.fill();
     if(border){ctx.lineWidth=lw;ctx.strokeStyle=border;ctx.stroke()}
   }
   function quad(ps,fill,color){
     ctx.beginPath();for(const [i,p] of ps.map(axis).entries()){if(i)ctx.lineTo(...p);else ctx.moveTo(...p)}
     ctx.closePath();ctx.fillStyle=fill;ctx.fill();ctx.strokeStyle=color;ctx.lineWidth=.55;ctx.stroke()
   }
   const ink=j=>j===r.rings.length-1?"#6eeabe":AIR[j];
   for(let g=-16;g<=16;g+=4){line([-17,g,0],[17,g,0],"#28495b",.6);line([g,-17,0],[g,17,0],"#28495b",.6)}
   const pin=[pose.offset*Math.cos(pose.bearing*A.DEG),pose.offset*Math.sin(pose.bearing*A.DEG),pose.T+pose.delta];
   ctx.setLineDash([3,5]);line(pin,[pin[0],pin[1],0],"#a4cee36d");ctx.setLineDash([]);
   function sweep(back){
    const stops=bundle.stops;
    for(let i=0;i<stops.length;i++){
       const q=stops[i],p=q.center,v=i?stops[i-1]:null;
       if((depth(p)>=0)!==back)continue;
       if(!v||v.ring!==q.ring){
          ctx.setLineDash([3,4]);line(v?v.center:pin,p,"#ebfafd70",1.3);ctx.setLineDash([])
       }else{line(v.center,p,ink(q.ring)+(back?"7e":"de"),back?1.1:1.55)}
       ball(p,back?2.45:3.05,ink(q.ring)+(back?"cb":"ff"));
       if(q.photos.length===2)ball(p,back?4.7:5.2,"#00000000",ink(q.ring)+"cd",.9)
    }
   }
   sweep(true);
   // Wire outlines are drawn only from the analytic member axes and physical boxes of this synthetic site.
   const parts=s.parts.filter(p=>["yard","shaft","chord","brace","tie","panel","crossarm","pole","cabinet","radio","tip","feeder"].includes(p.kind));
   for(const p of parts){
     const b=p.shapes[0];
     if(p.kind==="feeder"){const pts=b.pts||[];for(let i=1;i<pts.length;i++)line(pts[i-1],pts[i],"#d0919755",.65);continue}
     if(p.axis&&p.kind!=="panel"){line(...p.axis,p.kind==="chord"?"#d4ebed":p.zone===4?"#95bbf0":"#93aebbc4",p.kind==="chord"?1.5:.85);continue}
     if(b.kind==="round"){line(b.a,b.b,"#c6ebf0",1.1);continue}
     if(b.kind!=="box")continue;
     const verts=[];
     for(let q=0;q<8;q++){
       let v=b.c;
       for(let j=0;j<3;j++)v=A.mad(v,b.ax[j],(q&(1<<j)?.5:-.5)*b.d[j]);
       verts.push(v)
     }
     const color=p.kind==="yard"?"#5c849560":p.kind==="cabinet"?"#e6aa61c9":p.kind==="panel"?"#75efd7":"#67a79f";
     for(const face of [[0,1,3,2],[4,5,7,6],[0,2,6,4],[1,3,7,5],[2,3,7,6],[0,1,5,4]])quad(face.map(j=>verts[j]),color,"#afdddd91");
   }
   sweep(false);
   ball(pin,3.8,"#f9ffff","#104357");
   const q=axis(pin);ctx.font="12px 'Microsoft YaHei',sans-serif";ctx.fillStyle="#f1faf9";
   ctx.fillText("T",q[0]+7,q[1]-5);
   for(const fi of node.photos){
      const f=bundle.frames[fi];
      const b=f.basis,v=f.center,q=A.mad(v,b.slice(6),f.radius);
      quad([v,A.mad(q,b.slice(3,6),-4.4),A.mad(q,b.slice(3,6),4.4)],"#f5de8928","#fadd9166");
      line(v,q,"#fbe3939c",.7)
   }
   ball(node.center,5.6,"#fff","#16384a",1.6);ball(node.center,8,"#ffffff00","#fff",1.2);
   const p=axis(node.center),left=p[0]>w/2;
   const xx=left?23:w-145,yy=A.clamp(p[1]-19,12,h-65);
   ctx.beginPath();ctx.moveTo(p[0],p[1]);ctx.lineTo(left?xx+119:xx,yy+22);ctx.strokeStyle="#fff9";ctx.lineWidth=1;ctx.stroke();
   ctx.fillStyle="#143746";ctx.fillRect(xx,yy,119,51);ctx.strokeStyle="#8bbecb99";ctx.strokeRect(xx,yy,119,51);
   ctx.fillStyle="#fdffff";ctx.font="bold 13px 'Microsoft YaHei',sans-serif";ctx.fillText("第 "+(node.ring+1)+" 圈 · "+(node.station+1)+" 站",xx+9,yy+19);
   ctx.fillStyle="#b5e6db";ctx.font="12px 'Microsoft YaHei',sans-serif";ctx.fillText(node.photos.map(k=>fmt(bundle.frames[k].pitch)+"°").join("  /  "),xx+9,yy+38);
   timeline.max=bundle.stops.length;timeline.value=i+1;
   $("stamp7").textContent=config.id+" · T "+fmt(pose.T)+" m";
   $("shotMeta7").textContent=(i+1)+" / "+bundle.stops.length+" 站　·　半径 "+fmt(node.radius)+" m　·　相对高 "+fmt(node.center[2]-pose.delta)+" m";
   $("energyHero7").innerHTML='<b>'+e.photos+' 张</b><span>'+fmt(e.L)+' m</span><span>'+fmt(e.min)+'–'+pct(e.max)+'</span>';
 }
 function setFocus(){
    const config=national[index],s=buf.get(config.id)||A.create(config);
    const def=db.policies.find(k=>k.id===policy);
    const r=A.scheduled(def,A.observation(s.top+3,def.mode==="K"?{H:config.H,h:2*Math.round(s.nominalCenter/2)}:null));
    point=A.ringStart(r,1)+Math.floor(.18*A.ringLength(r,1));draw()
 }
 $("modelHero7").innerHTML=national.map((p,i)=>'<option value="'+i+'">'+p.H+" m · "+A.families[p.type].name+"</option>").join("");
 $("modelHero7").value=index;
 $("modelHero7").onchange=e=>{index=+e.target.value;setFocus()};
 $("heroPolicy7").onclick=e=>{
   const b=e.target.closest("[data-show]");if(!b)return;
   policy=b.dataset.show;
   for(const x of $("heroPolicy7").children)x.setAttribute("aria-pressed",String(x===b));
   setFocus()
 };
 $("jumpHero7").onclick=()=>G.inspectTemplate(national[index].id,policy);
 timeline.oninput=()=>{point=+timeline.value-1;draw()};
 canvas.onpointerdown=e=>{hold=[e.clientX,spin];canvas.setPointerCapture(e.pointerId)};
 canvas.onpointermove=e=>{if(hold){spin=hold[1]+(e.clientX-hold[0])*.45;draw()}};
 canvas.onpointerup=canvas.onpointercancel=()=>{hold=null};
 setFocus();
}
G.displayPath=displayPath
})(globalThis);
