/* Extended attachment rails for out-of-distribution stress. Preserve the existing tip, boxes and cabling.
One of the capacity positions may be vacant. The restraint pole is linked to two physically distinct rails. */
(function(G){
"use strict";
const A=G.Tower,ordinary=A.create,{sub,add,dot,unit,cross,Z,mad,mid,bar,rod,up,random,dist}=A;
function assemble(input){
 const site=ordinary(input),cfg=site.config,kind=cfg.frame8||"plain";
 if(kind==="plain")return site;
 if(!["wide","reserve","double"].includes(kind))throw Error("未知的支架变体");
 const lookup=new Map(site.parts.map(p=>[p.id,p])),L=cfg.levels.length;
 const rng=random(cfg.seed+810382);
 let count=0;
 for(let j=kind==="double"?Math.max(1,L-1):L;j<=L;j++){
   for(let k=1;k<=cfg.sector;k++){
      const tag="L"+j+"S"+k,arms=["L","U"].map(s=>lookup.get("BEAM"+s+"-"+tag));
      if(!arms.every(v=>v?.kind==="crossarm"))throw Error("找不到成对横担");
      const d=unit(sub(arms[0].axis[1],arms[0].axis[0])),v=cross(Z,d);
      const half=(cfg.density-1)*.425,extra=.54+.23*rng(),extension=half+extra,contact=[];
      const vacant=kind!=="wide";
      for(const arm of arms){
        const p=arm.axis[1],b=arm.shapes[1],to=Math.max(half+.22,dot(sub(b.c,p),v)+b.d[2]/2);
        // Retrofit the lateral member, never pile an overlapping second solid over the original horizontal member.
        const left=mad(p,v,-extension-.095),right=mad(p,v,to);
        arm.shapes[1]=bar(left,right,.068,.064);
        arm.extended=true;arm.lateral=[left,right];arm.evidence=["MOUNT","DETAIL"];
        const anchor=mad(p,v,-extension);
        if(vacant){
           arm.shapes.push(rod(up(anchor,-.048),up(anchor,.048),.063,10));
           contact.push({host:arm.id,p:anchor,role:"supported_by"})
        }
      }
      if(vacant){
        const id="SPARE-"+tag,c=A.classes.pole;
        const axis=[up(contact[0].p,-.31),up(contact[1].p,.31)];
        site.parts.push({id,kind:"pole",label:"预留空抱杆",zone:c[0],ifc:c[2],axis,layer:j,links:contact,
           shapes:[rod(...axis,.038,12)],assumed:true,evidence:["MOUNT"],note:"测试空置支点造成的遮挡，不增加设备台数"});
      }
      count++;
   }
 }
 site.frameKit={kind,count,study:"stress"};site.version="towerlab/1.4";
 return site;
}
Object.assign(A,{create:assemble});
})(globalThis);
