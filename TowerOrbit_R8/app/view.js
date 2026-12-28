/* Offline geometry viewer. Both viewports consume the exact buffers used by the visibility kernel. */
(function(G){
"use strict";
const A=G.Tower;
const {PI,TAU,E,N,Z,DEG,add,sub,mul,dot,cross,unit,len,mid,rot,clamp,mad}=A;
const heat=["#71869a","#fb7967","#eb9553","#f1cd55","#45dbaf"];
const $=k=>document.getElementById(k);
const toRgb=h=>[parseInt(h.slice(1,3),16),parseInt(h.slice(3,5),16),parseInt(h.slice(5,7),16)];
const rgb=A.palette.map(toRgb),ramp=heat.map(toRgb);
function frame(az,el){
 let c=Math.cos(az*DEG),s=Math.sin(az*DEG),b=Math.cos(el*DEG),a=Math.sin(el*DEG);
 return [[-s,c,0],[-a*c,-a*s,b],[c*b,s*b,a]];
}
function prepare(m,scene){
 const v=m.V,f=m.F,xyz=new Float32Array(f.length*3),attr=new Float32Array(f.length*3),col=new Uint8Array(f.length*3);
 for(let j=0;j<f.length;j+=3){
  const a=3*f[j],b=3*f[j+1],c=3*f[j+2],v1=[v[b]-v[a],v[b+1]-v[a+1],v[b+2]-v[a+2]],v2=[v[c]-v[a],v[c+1]-v[a+1],v[c+2]-v[a+2]];
  const n=unit(cross(v1,v2)),id=m.owner[j/3],z=scene.parts[id].zone;
  // Fixed face bands distinguish end faces and edges. No lights or reflectance.
  const scale=.76+.14*Math.abs(n[2])+.1*Math.abs(n[0]);
  for(let k=j;k<j+3;k++){
    for(let h=0;h<3;h++){xyz[3*k+h]=v[3*f[k]+h];col[3*k+h]=Math.round(scale*rgb[z][h])}
    attr[3*k]=id;attr[3*k+1]=z;attr[3*k+2]=scale;
  }
 }
 return {xyz,col,attr,count:f.length};
}
function paint(c,world,screen){
 const gl=c.getContext("webgl2",{antialias:true,alpha:true,preserveDrawingBuffer:true});
 if(!gl)return fallback(c,world,screen);
 const vert="#version 300 es\nprecision highp float;\nlayout(location=0) in vec3 xyz;layout(location=1) in vec3 tint;layout(location=2) in vec3 tag; uniform vec3 origin,r0,r1,r2;uniform int camera,mask,selected,pick,mode,points; uniform vec2 scale;uniform float psize; out vec3 rgb;flat out int discardIt; void main(){vec3 q=xyz-origin;vec3 v=vec3(dot(q,r0),dot(q,r1),dot(q,r2));int id=int(tag.x+.5), zone=int(tag.y+.5);discardIt=(mask>=0&&mask!=zone)?1:0;if(camera==1){float zz=max(.1,abs(v.z));vec2 q=v.xy/zz;float r=min(1.1,dot(q,q));float k=1.+r*(-.11257524+r*(.01487443+r*(-.02706411)));vec2 lens=vec2(q.x*k-.00017144*q.x*q.y+.0000001*(r+2.*q.x*q.x),q.y*k-.00008572*(r+2.*q.y*q.y)+.0000002*q.x*q.y);vec2 uv=vec2(2647.02,1969.28)+3713.29*lens;gl_Position=vec4((uv.x/2640.-1.)*zz,(1.-uv.y/1978.)*zz,v.z-.10,v.z);}else{gl_Position=vec4(v.xy*scale,-v.z/120.,1.);}rgb=tint;if(selected>=0&&camera==0&&points==0)rgb=id==selected?vec3(1.,.85,.36):rgb*.45;if(mode>0&&points==0&&camera==0)rgb=vec3(.19,.32,.39)*tag.z;if(points==1){gl_Position.z-=.00078;gl_PointSize=psize;if(mode==2&&tag.z>3.5)discardIt=1;if(tag.z<.5)discardIt=1;}if(pick==1){int j=id+1;rgb=vec3(float(j&255),float((j>>8)&255),float((j>>16)&255))/255.;}}";
 const frag="#version 300 es\nprecision highp float;precision highp int;in vec3 rgb;flat in int discardIt;uniform int points;out vec4 color;void main(){if(discardIt==1)discard;if(points==1&&distance(gl_PointCoord,vec2(.5))>.5)discard;color=vec4(rgb,1.);}";
 function shader(type,text){
   const o=gl.createShader(type);gl.shaderSource(o,text);gl.compileShader(o);
   if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(o));return o
 }
 const p=gl.createProgram();
 gl.attachShader(p,shader(gl.VERTEX_SHADER,vert));gl.attachShader(p,shader(gl.FRAGMENT_SHADER,frag));gl.linkProgram(p);
 if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p));gl.useProgram(p);
 const field={};for(const k of ["origin","r0","r1","r2","camera","mask","selected","pick","mode","points","scale","psize"])field[k]=gl.getUniformLocation(p,k);
 const triangles=gl.createVertexArray(), dots=gl.createVertexArray();
 const banks=Array.from({length:6},()=>gl.createBuffer());
 let count=0,pointCount=0;
 function upload(data,points){
   gl.bindVertexArray(points?dots:triangles);
   for(const [k,x] of [data.xyz,data.col,data.attr].entries()){
     gl.bindBuffer(gl.ARRAY_BUFFER,banks[(points?3:0)+k]);gl.bufferData(gl.ARRAY_BUFFER,x,gl.STATIC_DRAW);
     gl.enableVertexAttribArray(k);gl.vertexAttribPointer(k,3,k===1?gl.UNSIGNED_BYTE:gl.FLOAT,k===1,0,0)
   }
   if(points)pointCount=data.count;else{count=data.count;pointCount=0}
 }
 gl.enable(gl.DEPTH_TEST);gl.disable(gl.CULL_FACE);gl.disable(gl.DITHER);
 function draw(a,pick=false){
   gl.viewport(0,0,c.width,c.height);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
   gl.uniform3fv(field.origin,a.origin);for(let i=0;i<3;i++)gl.uniform3fv(field["r"+i],a.m[i]);
   gl.uniform2f(field.scale,2*a.ppm/a.w,2*a.ppm/a.h);
   gl.uniform1i(field.camera,screen?1:0);gl.uniform1i(field.mask,screen?-1:a.mask);
   gl.uniform1i(field.selected,a.sel);gl.uniform1i(field.mode,a.mode);gl.uniform1i(field.pick,pick?1:0);gl.uniform1i(field.points,0);
   gl.bindVertexArray(triangles);gl.drawArrays(gl.TRIANGLES,0,count);
   if(!screen&&!pick&&a.mode&&pointCount){
     gl.uniform1i(field.points,1);gl.uniform1f(field.psize,a.ratio*clamp(2.5+a.ppm/32,3,9));gl.bindVertexArray(dots);gl.drawArrays(gl.POINTS,0,pointCount);
   }
 }
 function identify(a,x,y){
   draw(a,true);const p4=new Uint8Array(4);
   gl.readPixels(Math.floor(x*c.width/a.w),c.height-1-Math.floor(y*c.height/a.h),1,1,gl.RGBA,gl.UNSIGNED_BYTE,p4);
   draw(a);
   return (p4[0]+p4[1]*256+p4[2]*65536)-1
 }
 return {upload,draw,identify,gl:true}
}
function fallback(c,world,screen){
 // CPU rasterizer with a z-buffer, for devices without WebGL.
 const ctx=c.getContext("2d");
 let data,points,ids;
 function upload(d,asPoints){if(asPoints)points=d;else{data=d;points=null}}
 function draw(a){
  const w=c.width,h=c.height,im=ctx.createImageData(w,h),out=im.data,zbuf=new Float32Array(w*h).fill(1e10);
  ids=new Int32Array(w*h).fill(-1);
  const v=data.xyz,attrs=data.attr,rgb=data.col;
  function map(src,i){
    const x=src[i]-a.origin[0],y=src[i+1]-a.origin[1],z=src[i+2]-a.origin[2],q=[x,y,z];
    let u=dot(a.m[0],q),d=dot(a.m[1],q),b=dot(a.m[2],q);
    if(screen){
      if(b<.1)return null;
      u/=b;d/=b;const r=Math.min(1.1,u*u+d*d),k=1+r*(-.11257524+r*(.01487443-.02706411*r));
      return [w*(2647.02+3713.29*(u*k-.00017144*u*d+.0000001*(r+2*u*u)))/5280,
              h*(1969.28+3713.29*(d*k-.00008572*(r+2*d*d)+.0000002*u*d))/3956,b]
    }
    return [w*(.5+u*a.ppm/a.w),h*(.5-d*a.ppm/a.h),-b]
  }
  for(let i=0;i<v.length;i+=9){
    if(!screen&&a.mask>=0&&attrs[i+1]!==a.mask)continue;
    const p=map(v,i),q=map(v,i+3),s=map(v,i+6);if(!p||!q||!s)continue;
    const l=Math.max(0,Math.floor(Math.min(p[0],q[0],s[0]))),r=Math.min(w-1,Math.ceil(Math.max(p[0],q[0],s[0]))),
        t=Math.max(0,Math.floor(Math.min(p[1],q[1],s[1]))),b=Math.min(h-1,Math.ceil(Math.max(p[1],q[1],s[1])));
    const x1=q[0]-p[0],x2=s[0]-p[0],y1=q[1]-p[1],y2=s[1]-p[1],den=x1*y2-y1*x2;
    if(l>r||t>b||Math.abs(den)<1.e-7)continue;
    const col=(!screen&&a.mode)?[42,72,86]:(!screen&&attrs[i]===a.sel)?[255,211,61]:[rgb[i],rgb[i+1],rgb[i+2]];
    for(let y=t;y<=b;y++)for(let x=l;x<=r;x++){
      const dx=x+.5-p[0],dy=y+.5-p[1],u=(dx*y2-dy*x2)/den,k=(dy*x1-dx*y1)/den;
      if(u<0||k<0||u+k>1)continue;
      const z=screen?1/((1-u-k)/p[2]+u/q[2]+k/s[2]):p[2]+u*(q[2]-p[2])+k*(s[2]-p[2]),j=y*w+x;
      if(z<zbuf[j]){zbuf[j]=z;ids[j]=attrs[i];out[j*4]=col[0];out[j*4+1]=col[1];out[j*4+2]=col[2];out[j*4+3]=255}
    }
  }
  ctx.putImageData(im,0,0);
  if(a.mode&&!screen&&points)for(let j=0;j<points.count;j++){
    let i=j*3,attr=points.attr[i+2];if(!attr||(attr===4&&a.mode===2)||(a.mask>=0&&points.attr[i+1]!==a.mask))continue;
    let p=map(points.xyz,i);if(p[0]<0||p[1]<0||p[0]>=w||p[1]>=h||zbuf[Math.floor(p[1])*w+Math.floor(p[0])]<p[2]-.13)continue;
    ctx.fillStyle=heat[attr];ctx.beginPath();ctx.arc(p[0],p[1],2.2*a.ratio,0,TAU);ctx.fill()
  }
 }
 return {upload,draw,gl:false,identify:(a,x,y)=>ids[Math.floor(y*c.height/a.h)*c.width+Math.floor(x*c.width/a.w)]}
}
function size(c,w,h,q){
 const ww=Math.round(q*w),hh=Math.round(q*h);
 if(c.width!==ww||c.height!==hh){c.width=ww;c.height=hh}
}
function context(c,w,h,q){size(c,w,h,q);const g=c.getContext("2d");g.setTransform(q,0,0,q,0,0);g.clearRect(0,0,w,h);return g}
function stroke(c,p,col,width=1,dash=[]){
 if(!p.length)return;
 c.lineWidth=width;c.strokeStyle=col;c.beginPath();c.setLineDash(dash);
 p.forEach((a,i)=>i?c.lineTo(...a):c.moveTo(...a));c.stroke();c.setLineDash([])
}
function dotAt(c,p,r,col){c.fillStyle=col;c.beginPath();c.arc(...p,r,0,TAU);c.fill()}
function bootView(actions){
 const canvas=$("geometry"),front=$("overlay"),cam=$("pov"),box=$("sight");
 const v={scene:null,m:null,route:null,pose:null,az:33,el:13,dy:0,dx:0,scale:1,sel:-1,mask:-1,mode:0,fr:0,view:"all",data:null,active:false};
 const model=paint(canvas,v,false),preview=paint(cam,v,true);
 const centerRatio=()=>box.clientWidth>600?.424:box.clientWidth>470?.44:.48;
 let pending=0,a=null,hot=[],buttons=[],moving=false,oldProjection;
 function updateCam(){
    if($("cornerCam").hidden||!v.bundle||!v.bundle.frames[v.fr])return;
    const f=v.bundle.frames[v.fr],m=f.basis,w=cam.clientWidth;
    if(w<20)return;
    const px=Math.min(1130,Math.max(480,Math.round(w*2)));
    size(cam,px,px*3956/5280,1);
    preview.draw({w:1,h:1,m:[m.slice(0,3),m.slice(3,6),m.slice(6,9)],ppm:1,mask:-1,sel:-1,mode:0,origin:f.center});
    $("camTitle").textContent="第 "+(f.ring+1)+" 圈 · 第 "+(f.station+1)+" 站";
    $("camCaption").textContent=A.round(f.center[2],1)+" m　"+A.round(f.pitch,1)+"°　"+(v.data? v.data.frameCounts[v.fr]+" 点":"原图视场")
 }
 function draw(){
   pending=0;
   const w=box.clientWidth,h=box.clientHeight;
   if(!v.scene||!v.route||w<180||h<130)return;
   const f=v.bundle.frames[v.fr];const pp=v.scene.top;
   const m=frame(v.az,v.el);
   const top=Math.max(pp,...v.bundle.stops.map(r=>r.center[2])),radius=Math.max(12,...v.bundle.stops.map(r=>r.radius));
   const expand=v.view==="all"&&$("drawRoute").checked;
   const zTop=expand?top:pp,dim=(zTop+.65)*Math.cos(v.el*DEG)+(expand?(radius+v.scene.half+2):2*v.scene.half)*Math.sin(v.el*DEG);
   const viewport=Math.min((w-(w>550?114:42))/(2*(expand?radius+1:Math.max(6,v.scene.half))), (h-37)/Math.max(7,dim));
   let ppm=Math.max(1,v.scale*viewport),c=v.center||[0,0,(zTop+(expand?(radius-v.scene.half)*Math.tan(v.el*DEG):0))/2];
   if(v.view==="top"){ppm=v.scale*Math.min(h,w)/15;c=[0,0,0]}
   if(v.view==="band")ppm=v.scale*Math.min(h,w)/Math.max(10,pp/8*1.6);
   if(v.view==="head")ppm=v.scale*Math.min(w/11,h/Math.max(11,pp-c[2]+7));
   if(v.view==="base")ppm=v.scale*Math.min(w,h)/(v.scene.half*2.48);
   if(v.view==="object")ppm=v.scale*Math.min(w,h)/v.span;
   const x0=w*(v.view==="all"&&!$("cornerCam").hidden?centerRatio():.5)+v.dx,y0=h*.50+v.dy;
   c=mad(mad(c,m[0],(w*.5-x0)/ppm),m[1],(y0-h*.5)/ppm);
   const q=model.gl?(moving?1.22:Math.min(2.7,Math.max(2,devicePixelRatio))):moving?.75:1.6;
   const proj=p=>{const x=sub(p,c);return [w*.5+ppm*dot(x,m[0]),h*.5-ppm*dot(x,m[1])]};
   oldProjection=proj;
   a={w,h,ppm,m,origin:c,mask:v.mask,sel:v.sel,mode:v.mode,ratio:q};
   size(canvas,w,h,q);model.draw(a);
   const back=context($("ground"),w,h,2),over=context(front,w,h,2);
   for(let k=-20;k<=20;k+=2){
     const t=Math.sqrt(20*20-k*k);
     for(const p of [[[-t,k,0],[t,k,0]],[[k,-t,0],[k,t,0]]])stroke(back,p.map(proj),k===0?"#73acc451":"#95bbd12b",k===0?1.1:.7);
   }
   hot=[];buttons=[];
   if($("drawRoute").checked){
     const seen=[];
     for(let j=0;j<v.route.rings.length;j++){
       const n=A.ringLength(v.route,j),baseIndex=A.ringStart(v.route,j),sloping=v.route.spans?.[j]||v.route.changes?.[j]||0;
       const row=v.route.rings[j],r=row[0],z=row[1]+v.pose.delta,t=v.pose.bearing*DEG;
       const ctr=[v.pose.offset*Math.cos(t),v.pose.offset*Math.sin(t),z],xy=proj(ctr);
       const ink=j===f.ring?"#ffbd69":j===v.route.rings.length-1?"#67dcae":"#7ccdde";
       const rr=r*ppm,rr2=rr*Math.sin(v.el*DEG);
       if(!sloping)for(const [g,side] of [[back,1],[over,0]]){
          g.strokeStyle=ink+(j===f.ring?"e5":side?"79":"ac");g.lineWidth=j===f.ring?1.7:1.;
          g.beginPath();g.ellipse(...xy,rr,rr2,0,PI*side,PI*(1+side));g.stroke()
       }
       for(let k=0;k<n;k++){
         const q0=v.bundle.stops[baseIndex+k].center,point=proj(q0),ctx=dot(sub(q0,ctr),m[2])>0?over:back;
         if(sloping&&k>0)stroke(ctx,[proj(v.bundle.stops[baseIndex+k-1].center),point],ink+"b2");
         if(!k&&baseIndex>0&&v.view==="all"){
           ctx.save();ctx.setLineDash([3,5]);stroke(ctx,[proj(v.bundle.stops[baseIndex-1].center),point],"#b9dbe095");ctx.restore()
         }
         const u=v.bundle.stops[baseIndex+k];
         const alt=u.alternate&&u.photos.length===1;
         dotAt(ctx,point,j===f.ring?2.85:2.05,alt?"#ffbb90":ink);
         if(u.photos.length===2){
           ctx.beginPath();ctx.strokeStyle=j===f.ring?"#ffeac9":"#afc9df";ctx.lineWidth=.85;ctx.arc(point[0],point[1],j===f.ring?4.7:3.85,0,TAU);ctx.stroke()
         }
         hot.push({p:point,j,k})
       }
       if(v.view==="all"&&v.scale<1.4){
          let side=j%2?1:-1;
          if(j==3&&w>=520)side=-1;
          const pointX=xy[0]+side*rr,ty=xy[1],xx=clamp(pointX+side*23,12,w-12);
          if(ty>11&&ty<h-14&&Math.abs(pointX-xx)>6&&pointX>=0&&pointX<=w){
           if(seen.some(r=>Math.abs(ty-r[1])<20&&Math.abs(xx-r[0])<30))continue;
           seen.push([xx,ty]);
           stroke(over,[[pointX,ty],[xx,ty]],ink+"93");
           dotAt(over,[xx,ty],9,ink);over.fillStyle="#092433";over.font="bold 11px Arial";
           over.textAlign="center";over.fillText(j+1,xx,ty+4);
           buttons.push({p:[xx,ty],j,k:f.station});
          }
       }
     }
     const cc=f.center,M=f.basis,forward=M.slice(6),to=mad(cc,forward,Math.min(14,f.radius));
     stroke(over,[proj(cc),proj(to)],"#ffcf76c2",1.35,[5,4]);
     const hull=[[1,1],[-1,1],[-1,-1],[1,-1]].map(([x,y])=>proj(mad(mad(mad(cc,forward,2.28),M.slice(0,3),1.62*x),M.slice(3,6),1.21*y)));
     over.fillStyle="#ffca6240";over.beginPath();hull.forEach((p,i)=>i?over.lineTo(...p):over.moveTo(...p));over.closePath();over.fill();
     stroke(over,hull.concat([hull[0]]),"#f9c371e0",1.3);
     for(const p of hull)stroke(over,[proj(cc),p],"#ffcb78ab",1.);
     dotAt(over,proj(cc),6,"#fff8df");dotAt(over,proj(cc),4,"#eb7a17");
     const mark=[v.pose.offset*Math.cos(v.pose.bearing*DEG),v.pose.offset*Math.sin(v.pose.bearing*DEG),v.pose.T+v.pose.delta];
     const mp=proj(mark);
     stroke(over,[[mp[0]-5,mp[1]],[mp[0]+5,mp[1]]],"#ffffffb0");
     stroke(over,[[mp[0],mp[1]-5],[mp[0],mp[1]+5]],"#ffffffb0")
   }
   if(v.sel>=0){
     const e=v.scene.parts[v.sel],bb=e.bounds;
     const pts=Array.from({length:8},(_,k)=>proj([bb[k%2?3:0],bb[k&2?4:1],bb[k&4?5:2]]));
     const x1=Math.min(...pts.map(t=>t[0])),x2=Math.max(...pts.map(t=>t[0])),
           y1=Math.min(...pts.map(t=>t[1])),y2=Math.max(...pts.map(t=>t[1]));
     over.strokeStyle="#ffda7d";over.setLineDash([3,3]);over.strokeRect(x1-4,y1-4,x2-x1+8,y2-y1+8);over.setLineDash([]);
   }
   over.textAlign="center";over.font="600 11px Arial";
   for(const [vec,col,txt] of [[E,"#ed9c84","X"],[N,"#78dfb7","Y"],[Z,"#9fcbfa","Z"]]){
     const u=dot(vec,m[0]),j=-dot(vec,m[1]);if(Math.hypot(u,j)<.12)continue;
     stroke(over,[[39,36],[39+u*18,36+j*18]],col,1.5);
     over.fillStyle=col;over.fillText(txt,39+u*26,40+j*26);
   }
   const ruler=10**Math.floor(Math.log10(72/ppm)),step=([5,2,1].find(k=>ruler*k*ppm<=89)||1)*ruler;
   const y=h-(w>535?37:16);
   stroke(over,[[14,y-4],[14,y],[14+step*ppm,y],[14+step*ppm,y-4]],"#b7d2dd",1.2);
   over.textAlign="left";over.fillStyle="#cae0e6";over.fillText(A.round(step,3)+" m",16,y-7);
   if(v.active){v.az=(v.az+.22)%360;ask()}
 }
 function ask(){if(!pending)pending=requestAnimationFrame(draw)}
 function setModel(s,m){
    v.scene=s;v.m=m;v.data=null;v.sel=-1;v.mask=-1;v.mode=0;
    const gpu=prepare(m,s);model.upload(gpu,false);preview.upload(gpu,false);
    focus("all",true)
 }
 function setRoute(p,pose,fr=0){
    v.route=p;v.pose=pose;v.bundle=A.stations(p,pose);
    v.fr=clamp(fr,0,v.bundle.frames.length-1);ask();updateCam()
 }
 function setFrame(fr){v.fr=clamp(fr,0,v.bundle.frames.length-1);ask();updateCam()}
 function focus(type,reset=false,idx=0){
    v.view=type;v.center=null;v.dx=0;v.dy=0;v.scale=1;
    if(reset)v.az=36;
    v.el=type==="top"?89.95:type==="base"?23:type==="all"?13:10;
    const h=v.scene.top;
    if(type==="head")v.center=[0,0,h-4.7];
    if(type==="base")v.center=[0,0,1.25];
    if(type==="band")v.center=[0,0,(idx+.5)*v.scene.steel/8];
    if(type==="object"&&v.sel>=0){
       const p=v.scene.parts[v.sel];v.center=p.position.slice();v.span=Math.max(1.1,len(p.dimensions)*1.55);
    }
    ask();
 }
 function results(draw,answer){
    v.data=answer;
    if(answer){
      const size=draw.zone.length,attr=new Float32Array(size*3),col=new Uint8Array(size*3);
      for(let j=0;j<size;j++){attr.set([draw.object[j],draw.zone[j],answer.result[j]],j*3);col.set(ramp[answer.result[j]],3*j)}
      model.upload({xyz:new Float32Array(draw.P),col,attr,count:size},true);
    }else v.mode=0;
    updateCam();ask();
 }
 let down=null;
 function loc(e){const q=front.getBoundingClientRect();return [e.clientX-q.left,e.clientY-q.top]}
 front.onpointerdown=e=>{if(!a)return;down={p:loc(e),drag:0,pan:e.shiftKey||e.button===2};front.setPointerCapture(e.pointerId)};
 front.oncontextmenu=e=>e.preventDefault();
 front.onpointermove=e=>{
    if(!down)return;
    const t=loc(e),x=t[0]-down.p[0],y=t[1]-down.p[1];down.p=t;down.drag+=Math.hypot(x,y);
    if(down.drag<3)return;
    moving=true;
    if(down.pan){v.dx+=x;v.dy+=y}
    else{v.az=(v.az-x*.43+360)%360;v.el=clamp(v.el+y*.22,3,89.95)}
    ask()
 };
 front.onpointerup=e=>{
    if(!down)return;
    if(down.drag<4){
       const pos=loc(e),d=o=>Math.hypot(o.p[0]-pos[0],o.p[1]-pos[1]);
       const b=buttons.find(t=>d(t)<12)||hot.find(t=>d(t)<6);
       if(b)actions.setStop(b.j,b.k);
       else{
         const i=model.identify(a,...pos);
         if(i>=0&&i<v.scene.parts.length)actions.select(i);else{v.sel=-1;ask()}
       }
    }
    down=null;moving=false;ask();
 };
 front.onpointercancel=()=>{down=null;moving=false;ask()};
 front.onwheel=e=>{e.preventDefault();if(!a)return;const q=loc(e),before=v.scale;
    v.scale=clamp(v.scale*Math.exp(-e.deltaY*.0014),.4,25);
    const factor=v.scale/before,fx=a.w*(v.view==="all"&&!$("cornerCam").hidden?centerRatio():.5);
    v.dx=(q[0]-fx)*(1-factor)+v.dx*factor;v.dy=(q[1]-a.h*.5)*(1-factor)+v.dy*factor;ask()
 };
 front.onkeydown=e=>{
   if(["ArrowLeft","ArrowRight","ArrowUp","ArrowDown","+","-","0"].includes(e.key)){
    e.preventDefault();
    if(e.key==="0")focus("all",true);
    if(e.key==="ArrowLeft"||e.key==="ArrowRight")v.az+=e.key==="ArrowLeft"?8:-8;
    if(e.key==="ArrowUp"||e.key==="ArrowDown")v.el=clamp(v.el+(e.key==="ArrowUp"?5:-5),3,89.95);
    v.scale=clamp(v.scale*(e.key==="+"?1.2:e.key==="-"?.84:1),.4,25);ask()
   }
 };
 function resize(){
    $("cornerCam").style.maxWidth=Math.max(90,(box.clientHeight-64)*5280/3956)+"px";
    ask();requestAnimationFrame(updateCam)
 }
 new ResizeObserver(resize).observe(box);new ResizeObserver(updateCam).observe(cam);
 return {v,setModel,setRoute,setFrame,focus,results,ask,resize,updateCam,webgl:model.gl,draw,model,preview};
}
G.bootView=bootView;
})(globalThis);
