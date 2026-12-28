/* Post-audit shape refinement. Preserves frozen basic scenes byte-for-byte when no kit is specified.
   Uses observed design motifs, not copied coordinates of an inspected antenna. */
(function(G){
"use strict";
const A=G.Tower,{add,sub,mul,mad,cross,up,mid,unit,rot,rotateBasis,DEG,PI,TAU,Z,rod,box,bar,at}=A;
const basic=A.create;
function refit(input){
 const s=basic(input),cfg=s.config;
 if(!cfg.detail)return s;
 const dict=new Map(s.parts.map(p=>[p.id,p]));
 const link=(host,p)=>({host:typeof host==="string"?host:host.id,p:[...p],role:"supported_by"});
 function component(id,kind,shape,links,meta={}){
    const c=A.classes[kind],p={id,kind,label:c[1],zone:c[0],ifc:c[2],shapes:Array.isArray(shape)?shape:[shape],
      links,evidence:["DETAIL"],assumed:true,note:"依据照片模型中的形态补建，部件连接和数量为假设",...meta};
    dict.set(id,p);s.parts.push(p);return p;
 }
 // Fins are part of the assembly envelope, not extra semantic votes in coverage.
 function fins(p,dir,width,depth,k){
    const b=p.shapes[0],f=mad(b.c,dir,b.d[0]/2+depth/2-.0004),long=b.ax[1];
    for(let i=0;i<k;i++){
      const delta=(-.44+.88*i/(k-1))*width;
      p.shapes.push(box(mad(f,long,delta),[depth,.0045,b.d[2]-.033],b.ax));
    }
    p.evidence=["BOX","DETAIL"];p.finCount=k;
 }
 const poles=s.parts.filter(p=>p.kind==="pole");
 for(const post of poles){
    const suffix=post.id.slice(4),radio=dict.get("RR-"+suffix),layer=post.layer;
    const h=cfg.levels[layer-1],skey=suffix.split("P")[0],arm=dict.get("BEAMU-"+skey);
    const dir=unit(sub(...arm.axis.slice().reverse())),along=cross(Z,dir),start=mid(...post.axis);
    fins(radio,mul(dir,radio.onLeg?1:-1),.30,.036,21);
    // Retain distinct upper/lower clamps and backplates, but keep the part ID unchanged.
    for(const k of ["U","L"]){
      const clamp=dict.get("CL-"+suffix+k);
      const anchor=clamp.links[0].p;
      for(const sign of [-1,1]){
        const v=mad(anchor,along,sign*.044);
        clamp.shapes.push(rod(mad(v,dir,-.07),mad(v,dir,.082),.008,6));
      }
    }
    if(cfg.density>1)continue;
    const sector=Number(skey.split("S")[1]),three=cfg.type==="A3";
    const side=1,axis=mul(along,side);
    const doubleBox=three?((layer===1&&sector<=2)||(layer>1&&sector!==2)):layer===1;
    if(doubleBox){
       let source=post,c0=up(start,.345);
       if(radio.onLeg){
         source=dict.get(dict.get("RB-"+suffix).links[0].host);
         const [a,b]=source.axis,z0=h+.19;
         c0=A.lerp(a,b,(z0-a[2])/(b[2]-a[2]));
       }
       const mount=mad(mad(c0,axis,radio.onLeg?.26:.205),dir,radio.onLeg?.185:0),housing=mad(mount,axis,.081);
       const clip=component("REAR-"+suffix,"radio_plate",bar(c0,mount,.085,.138),[link(source,c0)],{layer});
       const item=component("RRX-"+suffix,"radio",box(housing,[.162,.286,.426],rotateBasis(axis)),[link(clip,mount)],
              {hang:housing[2],layer,onLeg:radio.onLeg,portsKnown:false,note:"附加箱体仅假设挂装，端口去向不明"});
       fins(item,axis,.286,.031,19);s.layers[layer-1].boxes.push(item.id);
    }
    const addShort=cfg.type==="A4"||layer===1;
    if(addShort){
      const spread=.80,q=mad(start,along,spread);
      const points=post.links.map(l=>mad(l.p,along,spread));
      for(let j=0;j<2;j++){
         const rail=dict.get(post.links[j].host),p0=post.links[j].p;
         const old=rail.shapes[1];
         rail.shapes[1]=bar(mad(p0,along,-.16),mad(p0,along,spread+.13),old.d[0],old.d[1]);
      }
      const shortPost=component("AUX-MST-"+suffix,"pole",rod(up(q,-1.16),up(q,1.16),.036,10),
        points.map((p,j)=>link(post.links[j].host,p)),{layer,axis:[up(q,-1.16),up(q,1.16)]});
      const near=mad(q,dir,.235),c=mad(near,dir,.078),links=[];
      for(let j of [-1,1]){
        const pt=up(near,j*.405),root=up(q,j*.405);
        const fix=component("AUX-FIX-"+suffix+(j<0?"L":"U"),"bracket",
          [bar(root,pt,.052,.082),rod(up(root,-.06),up(root,.06),.059,10)],[link(shortPost,root)],{layer});
        links.push(link(fix,pt));
      }
      const panel=component("FLAT-"+suffix,"panel",box(c,[.156,.486,1.42],rotateBasis(dir)),links,
        {layer,sector,hang:h,variant:"short",label:"带背鳍短板",axis:[up(c,-.71),up(c,.71)],tilt:0,
          note:"参考短板外形生成，不虚构型号或线端连接"});
      const base=panel.shapes[0];
      // Split the rear fin array around two mounting strips.
      for(let m=0;m<29;m++){
         const u=(m-14)*.014;
         if(Math.abs(u)<.052)continue;
         panel.shapes.push(box(mad(mad(near,dir,-.015),along,u),[.031,.0035,1.22],base.ax));
      }
      (s.layers[layer-1].short||=[]).push(panel.id);
    }
 }
 for(const p of s.parts){
   if(p.kind==="joint"&&s.families.form==="angle"){
     const u=unit([p.anchor[0],p.anchor[1],0]),v=cross(Z,u);
     const o=p.anchor;
     p.shapes.push(box(o,[.157,.13,.21],rotateBasis(u)));
     for(let k of [-1,1])for(let i of [-1,1]){
       let x=up(mad(o,v,k*.044),i*.055);
       p.shapes.push(rod(mad(x,u,.04),mad(x,u,.104),.011,6));
     }
   }
 }
 s.version="towerlab/1.1";
 return s;
}
const detailed=[
 {...A.preset("S01"),id:"S11",title:"三角塔 · 背鳍与多机挂装",detail:true},
 {...A.preset("S02"),id:"S12",title:"四角塔 · 双排支撑与箱体",detail:true}
];
Object.assign(A,{create:refit,detailed});
})(globalThis);
