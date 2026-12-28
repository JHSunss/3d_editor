/* Every hard rule has a measured quantity and an independently evaluated failure condition. */
(function(G){
"use strict";
const A=G.Tower,{PI,E,N,Z,O,add,mul,sub,dist,mid,dot,len,unit,cross,local,round,pointGap,aabbIntersects,sat,boxProxy,zones}=A;
const definition={
 I01:"编号、实体和尺度完整",M01:"三角面有限、非退化、边界闭合",S01:"支承关系存在并可追到地坪",S02:"锚点同时落在子体和支承体上",
 S03:"主材逐节连续且从塔脚延伸至钢顶",S04:"斜杆连接两个不同节点，不自动焊接交点",S05:"各站位支承件完整，板件有两处不同夹具",
 G01:"主要外壳间无实体冲突",G02:"外壳不穿主材或非安装杆件",G03:"未指定的线缆不得穿过封闭箱体或天线",
 W01:"跳线两端接到设备，竖向馈线边界有据",W02:"线段方向、段长与半径有效",G04:"跳线、馈线不穿越主材和横担",P01:"分区和全高覆盖一个完整场景",
 P02:"基础落在地坪且柜体有基座",P03:"设备层标高和场地范围符合输入",S06:"主材半径不向上扩张，塔顶有附件"
};
function validate(s,m,options={}){
 const by=new Map(),errors=[],checks={},c=s.config;
 const tol=.002;
 const hit=(k,p,measured,limit,related,action,severity="blocker")=>{
   errors.push({rule:k,label:definition[k],id:p?.id||s.id,position:p?.position||[0,0,0],
       measured:typeof measured==="number"?round(measured,6):measured,limit,related:related||"",severity,action});
 };
 const count=(k,n=1)=>checks[k]=(checks[k]||0)+n;
 const gap=(obj,w)=>Math.min(...obj.shapes.map(g=>pointGap(g,w)));
 const zoneCnt=zones.map(()=>0);
 for(let i=0;i<s.parts.length;i++){
    const p=s.parts[i];count("I01");
    if(by.has(p.id)||!p.shapes.length||p.position?.length!==3||p.dimensions.some(x=>x<=0||!Number.isFinite(x))||
       !A.classes[p.kind]||p.zone!==A.classes[p.kind][0])hit("I01",p,p.id,"唯一、非空、有效分区",null,"重新生成缺失实体，修正编号与所属区");
    if(p.shapes.some(q=>(q.kind==="box"&&(q.d.some(n=>n<=0)||Math.abs(dot(cross(q.ax[0],q.ax[1]),q.ax[2])-1)>1e-6))||
       ((q.kind==="round"||q.kind==="path")&&q.r<=0)))hit("I01",p,"非法尺寸","正值且局部正交",null,"重建局部基底");
    zoneCnt[p.zone]++;by.set(p.id,p);
 }
 // Verify each mesh independently, including orientation of paired triangle edges.
 if(options.manifold!==false){
  const v=m.V,f=m.F;
  for(let i=0;i<s.parts.length;i++){
   const p=s.parts[i],edge=new Map(),span=m.vo[i+1]-m.vo[i],offset=m.vo[i];let bad=0;
   function addEdge(a,b){const k=(Math.min(a,b)-offset)*span+Math.max(a,b)-offset;const prev=edge.get(k)||0; edge.set(k,prev+(a<b?1:10000))}
   for(let j=m.fo[i];j<m.fo[i+1];j++){
     const a=f[3*j],b=f[3*j+1],c=f[3*j+2];
     const x=v[3*b]-v[3*a],y=v[3*b+1]-v[3*a+1],z=v[3*b+2]-v[3*a+2];
     const k=v[3*c]-v[3*a],l=v[3*c+1]-v[3*a+1],h=v[3*c+2]-v[3*a+2];
     if(!(Math.hypot(y*h-z*l,z*k-x*h,x*l-y*k)>1e-10)||m.owner[j]!==i||Math.min(a,b,c)<offset||Math.max(a,b,c)>=offset+span)bad++;
     addEdge(a,b);addEdge(b,c);addEdge(c,a);
   }
   for(const v of edge.values())if(v!==10001)bad++;
   count("M01",m.fo[i+1]-m.fo[i]);
   if(bad>0)hit("M01",p,bad,"0 个无效面或开口边",null,"核对三角化、端面和边方向");
  }
 }
 const memo=new Map();
 function rooted(p,stack){
   if(!p||stack.has(p.id))return false;
   if(p.kind==="yard")return p.id==="SITE"&&!p.links.length;
   if(memo.has(p.id))return memo.get(p.id);
   stack.add(p.id);
   let ok=p.links.length>0&&p.links.every(l=>rooted(by.get(l.host),stack));
   stack.delete(p.id);memo.set(p.id,ok);return ok;
 }
 const legIds=new Map(),faceCount=new Set(),roles=new Set(["panel","radio","cabinet","dish"]);
 const mechanical=new Set(["chord","shaft","tie","brace","secondary","ladder","crossarm","pole","deck","joint","collar","tip","lamp","tray"]);
 const solids=s.parts.filter(p=>roles.has(p.kind));
 const obstruction=s.parts.filter(p=>mechanical.has(p.kind));
 let maxGap=0;
 for(const p of s.parts){
   count("S01");
   if(!rooted(p,new Set()))hit("S01",p,p.links.map(l=>l.host).join(","),"所有路径终止于 SITE",null,"修正悬空、缺失父件或循环关系");
   for(const l of p.links){
     const u=by.get(l.host);count("S02");
     if(!u)continue;
     const limit=Math.max(gap(p,l.p),gap(u,l.p));
     maxGap=Math.max(maxGap,limit);
     if(!Number.isFinite(limit)||limit>tol)hit("S02",p,limit,"解析锚点误差 ≤ 0.002 m",l.host,"重新定位两个实体的共同锚点");
   }
   if(["chord","shaft"].includes(p.kind)){
     if(!legIds.has(p.leg))legIds.set(p.leg,[]);
     legIds.get(p.leg).push(p);
   }
   if(p.kind==="brace"){
     count("S04");
     const pair=p.links.map(u=>by.get(u.host));
     if(pair.length!==2||pair.some(u=>u?.kind!=="joint")||pair[0].leg===pair[1].leg||pair[1].node!==pair[0].node+1||
        p.crossing!=="no_joint"||p.axis.some((q,i)=>dist(q,p.links[i]?.p||O)>tol))hit("S04",p,pair.length,"相邻截面两个异腿节点",null,"将端点回接到对应节间，不从投影视图猜交点");
     faceCount.add([p.bay,p.face,p.side].join("."));
   }
   if(["panel","radio","pole","dish","bracket","crossarm","radio_plate","collar"].includes(p.kind)){
     count("S05");const kinds=p.links.map(l=>by.get(l.host)?.kind);
     const valid={panel:["bracket"],radio:["radio_plate"],pole:["crossarm"],dish:["crossarm"],bracket:["pole"],
             crossarm:["collar","shaft","chord"],radio_plate:["pole","shaft","chord"],collar:["chord","shaft"]};
     if(kinds.length===0||kinds.some(k=>!valid[p.kind].includes(k))||
         (["panel","pole"].includes(p.kind)&&(kinds.length!==2||p.links[0].host===p.links[1].host||Math.abs(p.links[1].p[2]-p.links[0].p[2])<.52)))
       hit("S05",p,kinds.join(","),valid[p.kind].join("/"),null,"重建上、下挂点和夹具支承链");
   }
   if(["foot","slab","cabinet","door","awning"].includes(p.kind)){
      count("P02");
      const parent=by.get(p.links[0]?.host);
      const target={foot:"yard",slab:"yard",cabinet:"slab",door:"cabinet",awning:"slab"};
      if(!parent||parent.kind!==target[p.kind]||(p.kind!=="door"&&Math.abs(p.bounds[2]-parent.bounds[5])>tol))
        hit("P02",p,p.bounds[2],"下沿贴合基础",parent?.id,"修正地坪标高、基座或柜体支承");
   }
   if(p.kind==="panel"){
     count("P03");
     if(Math.abs(p.hang-c.levels[p.layer-1])>.06||Math.abs(p.position[2]-p.hang)>.001||p.bounds[5]>s.top)
      hit("P03",p,p.hang,"层内挂高扰动 ≤ 0.06 m",p.layer,"核查层标高与天线外壳中心");
   }
   if(p.kind==="cabinet"&&[0,1,3,4].some(j=>Math.abs(p.bounds[j])>s.half-.16))hit("P03",p,p.position,"位于围栏内",null,"调整场坪和设备基础");
   if(p.kind==="jumper"||p.kind==="feeder"){
     const sh=p.shapes[0],pts=sh.pts;
     count("W01",2);
     if(!p.ports||p.ports.length!==2||p.links.length!==2||(p.kind==="jumper"&&p.ports[0].instance===p.ports[1].instance))
       hit("W01",p,p.ports?.length,"2 个端点",null,"补回端点，未知处保留待核");
     else p.ports.forEach((v,j)=>{
       const obj=by.get(v.instance);
       const hostShape=obj?.shapes[0];
       const shellError=p.kind==="jumper"&&hostShape?.kind==="box"?Math.abs(Math.max(...local(sub(v.p,hostShape.c),hostShape.ax).map((w,k)=>Math.abs(w)-hostShape.d[k]/2))):0;
       if(!obj||v.instance!==p.links[j].host||dist(v.p,p.links[j].p)>tol||dist(j?pts.at(-1):pts[0],v.p)>tol||gap(obj,v.p)>tol||shellError>tol||
          (p.kind==="jumper"&&obj.kind!==["panel","radio"][j])||(p.kind==="feeder"&&obj.kind!=="tray"))
         hit("W01",p,dist(j?pts.at(-1):pts[0],v.p),"端点与接口一致且贴合",v.instance,"按本体端口重排线段");
     });
     let min=Infinity;
     for(let i=1;i<pts.length;i++)min=Math.min(min,dist(pts[i],pts[i-1]));
     count("W02",pts.length-1);
     if(!(min>.001)||!(sh.r>0))hit("W02",p,min,"线段长度 > 1 mm，半径为正",null,"消除重合路径点");
   }
 }
 count("S03");count("S04");count("S06");
 const f=A.families[c.type];
 if(legIds.size!==f.n)hit("S03",null,legIds.size,f.n,null,"核对塔型与主材根数");
 if(faceCount.size!==(f.n===1?0:f.n*c.bays*2))hit("S04",null,faceCount.size,"每面每节两根斜材",null,"补齐节间腹杆");
 for(const [leg,parts] of legIds){
   parts.sort((p,q)=>p.bay-q.bay);
   if(parts.length!==c.bays)hit("S03",parts[0],parts.length,c.bays,leg,"补齐主材");
   let prev;
   for(const [k,p] of parts.entries()){
    count("S03");count("S06");
    const [a,b]=p.axis;
    const err=Math.max(Math.abs(a[2]-s.zz[k]),Math.abs(b[2]-s.zz[k+1]),prev?dist(prev,a):0,gap(p,a),gap(p,b));
    if(!(err<tol)||a[2]>=b[2]||p.bay!==k+1)hit("S03",p,err,"连续、端点误差 < 0.002 m",leg,"按共享节点重建接头");
    const inc=f.n===1?p.shapes[0].r2-p.shapes[0].r:Math.hypot(...b.slice(0,2))-Math.hypot(...a.slice(0,2));
    if(inc>tol)hit("S06",p,inc,"本模板收分非负",leg,"恢复节间收分或平行段");
    prev=b;
   }
 }
 const tip=by.get("TIP");
 if(!tip||Math.abs(tip.bounds[5]-c.H-c.tip)>.002||Math.abs(s.zz.at(-1)-c.H)>.002)hit("S06",tip,tip?.bounds[5],"钢顶与针顶分别匹配",null,"核查标高与顶端基座");
 if(zoneCnt.some(n=>n<1)||s.layers.some((x,i)=>x.panels.length!==c.sector*c.density||x.panels.some(id=>by.get(id)?.kind!=="panel")))
    hit("P01",null,zoneCnt,"七区非空，每层数量与参数一致",null,"补回站区、塔身或塔上遗漏构件");
 count("P01");
 // Separating-axis tests over enclosure OBBs. Round components use a conservative bounding prism.
 for(const [i,p] of solids.entries()){
  const a=p.shapes.map(boxProxy);
  for(const q of solids.slice(0,i).concat(obstruction)){
   const rule=roles.has(q.kind)?"G01":"G02";count(rule);
   if(!aabbIntersects(p.bounds,q.bounds))continue;
   if(q.kind==="crossarm"&&p.kind==="dish"&&p.links[0].host===q.id)continue;
   let overlap=0;
   for(const b of q.shapes){
    const c=boxProxy(b);
    for(const x of a)overlap=Math.max(overlap,sat(x,c));
   }
   if(overlap>.004)hit(rule,p,overlap,"包络交叠 ≤ 0.004 m",q.id,"调整挑臂长度、平台间隔或挂位，不得删除遮挡体");
  }
 }
 for(const p of s.parts.filter(t=>t.kind==="jumper"||t.kind==="feeder")){
  const q=p.shapes[0];
   for(const item of solids.concat(obstruction)){
   const key=roles.has(item.kind)?"G03":"G04";
   count(key);
   if(!aabbIntersects(p.bounds,item.bounds)||p.links.some(l=>l.host===item.id))continue;
   let bad=false;
   for(let j=1;j<q.pts.length&&!bad;j++){
     const seg=A.bar(q.pts[j-1],q.pts[j],q.r*2,q.r*2);
     for(const g of item.shapes){
       if(sat(seg,boxProxy(g))<=.001)continue;
       if(g.kind==="box"){bad=true;break}
       // The square proxy overestimates the edge of a cylindrical shaft. Check the actual radius.
       const a=q.pts[j-1],d=sub(q.pts[j],a);
       let l=0,h=1;
       for(let r=0;r<20;r++){
          const x=(l*2+h)/3,y=(l+2*h)/3;
          if(pointGap(g,A.mad(a,d,x))<=pointGap(g,A.mad(a,d,y)))h=y;else l=x;
       }
       if(pointGap(g,A.mad(a,d,(l+h)/2))<q.r-.001){bad=true;break}
     }
   }
   if(bad)hit(key,p,"线段包络相交","不穿越第三方外壳、主材和支架",item.id,"把线缆改道至安装件外侧");
  }
 }
 return {id:s.id,pass:!errors.some(e=>e.severity==="blocker"),errors,checks,maxGap,zoneCnt,
         objects:s.parts.length,relations:s.parts.reduce((n,p)=>n+p.links.length,0),triangles:m.F.length/3,vertices:m.V.length/3};
}
function generate(c,opts={}){const scene=A.create(c),m=A.mesh(scene),audit=validate(scene,m,opts);return {scene,m,audit}}
Object.assign(A,{definition,validate,generate});
})(globalThis);
