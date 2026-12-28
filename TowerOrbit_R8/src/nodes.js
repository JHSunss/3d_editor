/* Experimental angle-tower joint details. The two parameter values differ only in assembly
   partition. Placement, primitive shapes and exposed solids stay identical.
   The cross-looking diagonals are not assumed to be connected at their optical crossing. */
(function(G){
"use strict";
const A=G.Tower,previous=A.create,{Z,add,sub,mul,unit,mad,up,rod,box,cross,rotateBasis,index}=A;
const kits={legacy:"原样板",joined:"双面节点板 · 合并编号",split:"双面节点板 · 分件编号"};
function detailNodes(input){
 const s=previous(input),c=s.config,style=c.nodeKit??"legacy";
 if(typeof style!=="string"||!Object.hasOwn(kits,style))throw Error("未知节点构造");
 if(style==="legacy")return s;
 if(s.families.form!=="angle")throw Error("双面节点板只适用于本项目的角钢塔");
 const n=s.families.n,by=new Map(s.parts.map(p=>[p.id,p]));
 const list=[],node=(leg,j)=>by.get("NODE-"+(((leg+n)%n)+1)+"-"+index(j));
 const view=[0,1].map(v=>v?1:-1);
 const stamp="两侧夹板和紧固件按构型推断。板厚、孔距和螺栓规格未实测。";
 function unitPart(parent,id,title,shapes,points){
   if(style==="joined"){
     parent.shapes.push(...shapes);
     if(!parent.evidence.includes("NODE"))parent.evidence.push("NODE");
     return;
   }
   list.push({id,kind:"joint",label:title,zone:2,ifc:"IfcPlate",shapes,
        links:points.map(p=>({host:parent.id,p:p.slice(),role:"supported_by"})),
        evidence:["NODE"],assumed:true,note:stamp,variant:"joint_detail"});
 }
 function bolt(q,normal,half=.066){
    const a=mad(q,normal,-half),b=mad(q,normal,half);
    return [rod(a,b,.007,8),rod(b,mad(b,normal,.012),.013,6),rod(a,mad(a,normal,-.012),.013,6)]
 }
 function pair(p,direction,end){
    const normal=cross(direction,Z),ax=rotateBasis(normal);
    const h=end?.13:.188,shift=end*.049,base=up(p,shift);
    const shapes=[...bolt(p,normal,.044)];
    for(const sign of view){
      shapes.push(box(mad(mad(base,direction,.074),normal,sign*.031),[.008,.158,h],ax));
    }
    for(const t of [.045,.123])for(const z of view)
       shapes.push(...bolt(up(mad(base,direction,t),z*h*.305),normal));
    return shapes;
 }
 for(let k=0;k<n;k++){
   for(let j=0;j<=c.bays;j++){
     const p=node(k,j),o=p.anchor,normal=unit([o[0],o[1],0]),tag=(k+1)+"-"+index(j);
     const from=unit(sub(node(k-1,j).anchor,o)),to=unit(sub(node(k+1,j).anchor,o));
     const end=j===0?1:j===c.bays?-1:0;
     p.shapes=[box(o,[.086,.086,.092],rotateBasis(normal)),...pair(o,to,end)];
     p.note=stamp;p.evidence.push("NODE");
     unitPart(p,"GUS-"+tag,"相邻塔面节点板",pair(o,from,end),[o]);
     // A cover plate at alternating internal levels, through the common core.
     if(j>0&&j<c.bays&&j%2===0){
       const pieces=[];
       const side=cross(Z,normal);
       for(const v of view){
          const d=unit(add(normal,mul(side,v))),ax=rotateBasis(d);
          pieces.push(box(mad(o,d,.048),[.012,.116,.356],ax));
          for(const z of [-.142,-.095,.095,.142])pieces.push(...bolt(up(o,z),d,.062))
       }
       pieces.push(...bolt(o,normal,.068));
       unitPart(p,"SPL-"+tag,"主材拼接板",pieces,[o]);
     }
     // Paired seat clips at the actual end regions of a horizontal tie.
     if(j===c.bays)continue;
     const tie=by.get("TIE-"+tag),[a,b]=tie.axis,dir=unit(sub(b,a)),v=cross(dir,Z),ax=rotateBasis(v);
     const locations=[mad(a,dir,.204),mad(b,dir,-.204)],pieces=[];
     for(const x of locations){
       for(const sign of view)pieces.push(box(mad(x,v,sign*.031),[.008,.092,.082],ax));
       pieces.push(...bolt(x,v,.047));
     }
     unitPart(tie,"SEAT-"+tag,"横材端部夹片",pieces,locations);
   }
 }
 s.parts.push(...list);s.version="towerlab/1.3";
 return s;
}
Object.assign(A,{create:detailNodes,nodeKits:kits});
})(globalThis);
