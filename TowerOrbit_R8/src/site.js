/* Parametric site generator. Keep part IDs, geometric anchors and evidence separate from rendering. */
(function(G){
"use strict";
const A=G.Tower,{PI,TAU,DEG,E,N,Z,O,I,add,sub,mul,mad,dot,len,dist,cross,unit,rot,at,up,mid,lerp,clamp,round,rotateBasis,index,random,axes,box,rod,bar,angle,path,roundedPath,config,families,zones,labels}=A;
const classes={
 yard:[0,"场坪","IfcSlab"],foot:[0,"外露基础","IfcFooting"],slab:[0,"机柜基座","IfcSlab"],fence:[0,"通透围栏","IfcRailing"],gate:[0,"门扇","IfcRailing"],
 cabinet:[1,"地面机柜","IfcBuildingElementProxy"],door:[1,"机柜门","IfcPlate"],awning:[1,"雨棚与立柱","IfcCovering"],
 shoe:[2,"底板与锚栓","IfcPlate"],chord:[2,"塔腿主材","IfcColumn"],shaft:[2,"单管塔节","IfcColumn"],joint:[2,"节间连接板","IfcPlate"],
 tie:[2,"水平杆","IfcBeam"],brace:[2,"斜腹杆","IfcMember"],secondary:[2,"次腹杆","IfcMember"],ladder:[2,"爬梯与踏步","IfcMember"],
 deck:[2,"检修平台与栏杆","IfcMember"],bracket:[4,"设备夹具","IfcDiscreteAccessory"],crossarm:[4,"支架横担","IfcBeam"],
 pole:[4,"挂载抱杆","IfcMember"],collar:[4,"支架连接件","IfcDiscreteAccessory"],radio_plate:[4,"箱体背架","IfcPlate"],
 panel:[3,"板状天线","IfcCommunicationsAppliance"],radio:[3,"射频箱体","IfcCommunicationsAppliance"],dish:[3,"微波盘","IfcCommunicationsAppliance"],
 jumper:[5,"设备跳线","IfcCableSegment"],feeder:[5,"竖向馈线","IfcCableSegment"],tray:[5,"走线架","IfcCableCarrierSegment"],
 tip:[6,"接闪杆","IfcMember"],lamp:[6,"顶部灯具","IfcLightFixture"],top:[6,"顶部支座","IfcPlate"]};
function create(raw){
 const c=config(raw),r=random(c.seed),spec=families[c.type],n=spec.n,mono=n===1,theta=c.az*DEG;
 const parts=[],lookup=new Map(),layers=[],nodes=[],connect=[];
 const source=(kind)=>["chord","tie","brace","joint","secondary"].includes(kind)?(n===3?"B-LEG":"F-LEG"):["crossarm","pole","collar","bracket","panel"].includes(kind)?"MOUNT":kind==="shaft"?"MONO":["jumper","feeder","tray"].includes(kind)?"WIRE":kind==="radio"?"BOX":kind==="deck"?"PLATFORM":"SITE";
 function attach(host,p,role="supported_by"){return {host:typeof host==="string"?host:host.id,p:[...p],role}}
 function part(id,kind,shapes,links=[],extra={}){
  if(lookup.has(id))throw Error("构件编号重复 "+id);
  const a=classes[kind];
  const q={id,kind,label:a[1],zone:a[0],ifc:a[2],shapes:Array.isArray(shapes)?shapes:[shapes],links,
           evidence:[source(kind)],assumed:true,note:"参数化仿真构造，不代表现场实测",...extra};
  parts.push(q);lookup.set(id,q);return q;
 }
 const polar=i=>rot(theta+TAU*(i%n)/n),tangent=e=>cross(Z,e);
 const h0=c.pad+.04,H=c.H;
 const baseR=mono?c.base*.5:c.base/(2*Math.sin(PI/n)),topR=mono?c.neck*.5:c.neck/(2*Math.sin(PI/n));
 const radius=z=>baseR+(topR-baseR)*clamp((z-h0)/(H*c.straight-h0),0,1);
 let zz=Array.from({length:c.bays+1},(_,i)=>h0+(H-h0)*(c.refined?1-Math.pow(1-i/c.bays,1.35):i/c.bays));
 // Enforce the transition to the parallel head at a real bay boundary.
 if(c.straight<.995){
   let ix=zz.reduce((j,z,i)=>Math.abs(z-H*c.straight)<Math.abs(zz[j]-H*c.straight)?i:j,0);
   if(ix>0&&ix<c.bays&&H*c.straight>zz[ix-1]+.28&&H*c.straight<zz[ix+1]-.28)zz[ix]=H*c.straight;
 }
 const colRadius=z=>{
  if(mono)return radius(z);
  const k=bay(z),t=clamp((z-zz[k])/(zz[k+1]-zz[k]),0,1);
  return radius(zz[k])*(1-t)+radius(zz[k+1])*t;
 };
 function bay(z){const k=zz.findIndex(v=>v>=z-1e-8);return k<0?c.bays-1:Math.max(0,k-1)}
 const axis=(i,z)=>at(polar(i),z,mono?0:colRadius(z));
 const mainId=(i,j)=>(mono?"POLE-":"LEG-")+(1+i%n)+"-"+index(j+1);
 const mainAt=(i,z)=>mainId(i,bay(z));
 const nodeId=(i,j)=>"NODE-"+(i%n+1)+"-"+index(j);
 const footSide=mono?c.base+.76:clamp(.47+c.H*.005,.54,.88);
 const half=round(Math.max(5.9,baseR+3.65),3);
 const yard=part("SITE","yard",box([0,0,-.09],[2*half,2*half,.18]),[],{note:"塔基外露地坪为 z=0，未包含地下基础"});
 // Foundation chain, actual shaft axis and separate transition pieces.
 for(let i=0;i<n;i++){
   const e=polar(i),s=tangent(e),base=axis(i,h0),bp=at(e,0,mono?0:baseR);
   const ft=part("PAD-"+(i+1),"foot",box(up(bp,c.pad*.5),[footSide,footSide,c.pad]),[attach(yard,bp)]);
   const steel=mono?c.base+.35:footSide*.78;
   const shapes=[mono?rod(up(base,-.04),base,steel*.5,24):box(up(base,-.02),[steel,steel,.04])];
   const num=mono?12:4;
   for(let j=0;j<num;j++){const pos=mad(base,rot(TAU*(j+.5)/num),steel*(mono?.433:.485));shapes.push(rod(up(pos,-.036),up(pos,.065),mono?.024:.015,6))}
   let host=part("SHOE-"+(i+1),"shoe",shapes,[attach(ft,up(base,-.04))]);
   for(let j=0;j<c.bays;j++){
     const a=axis(i,zz[j]),b=axis(i,zz[j+1]),w=.121-.052*j/c.bays;
     const shape=mono?rod(a,b,radius(a[2]),20,radius(b[2])):spec.form==="angle"?angle(a,b,w,Math.min(.011,w*.12),unit(add(mul(e,-1),s))):rod(a,b,w*.89,12,w*.89-.006);
     host=part(mainId(i,j),mono?"shaft":"chord",shape,[attach(host,a)],{leg:i+1,bay:j+1,axis:[a,b],section:spec.form});
   }
   for(let j=0;j<=c.bays;j++){
    const p=axis(i,zz[j]);
    const g=mono?radius(p[2])+.055:.118;
    const plate=mono||spec.form==="tube"?rod(up(p,-.04),up(p,.04),g,mono?24:12):
                   box(p,[.155,.155,.19],rotateBasis(e));
    const hosts=[attach(mainId(i,Math.max(j-1,0)),p)];
    if(j>0&&j<c.bays)hosts.push(attach(mainId(i,j),p));
    const hardware=[plate];
    if(mono){for(let k=0;k<10;k++){const a=mad(p,rot(k*TAU/10),g-.028);hardware.push(rod(up(a,-.048),up(a,.058),.012,6))}}
    const joint=part(nodeId(i,j),"joint",hardware,hosts,{leg:i+1,node:j,anchor:p});
    nodes.push([joint.id,p]);
   }
 }
 // Offset diagonals connect at the node collars. An optical X does not create a node.
 if(!mono)for(let i=0;i<n;i++){
   const dir=rot(theta+(i+.5)*TAU/n),leg=(i+1)%n;
   for(let j=0;j<=c.bays;j++){
    const a=axis(i,zz[j]),b=axis(leg,zz[j]);
    part("TIE-"+(i+1)+"-"+index(j),"tie",bar(a,b,.055,.048),[attach(nodeId(i,j),a),attach(nodeId(leg,j),b)],{axis:[a,b]});
    if(j===c.bays)continue;
    for(const k of [0,1]){
     const m=k?leg:i,h=k?i:leg,dis=k?.036:-.036;
     const start=mad(axis(m,zz[j]),dir,dis),end=mad(axis(h,zz[j+1]),dir,dis);
     const id="WEB-"+(i+1)+"-"+index(j+1)+(k?"B":"A");
     const w=round(.052-.018*j/c.bays,5);
     const shape=spec.form==="tube"?rod(start,end,w*.47,8):angle(start,end,w,.005,k?dir:mul(dir,-1));
     const web=part(id,"brace",shape,[attach(nodeId(m,j),start),attach(nodeId(h,j+1),end)],{axis:[start,end],face:i+1,bay:j+1,side:k,section:spec.form,crossing:"no_joint"});
     if(c.refined&&k===(j%2)&&j<.65*c.bays){
        const center=lerp(start,end,.44), p=mad(axis(h,zz[j]),dir,dis);
        part("AUX-"+id,"secondary",bar(p,center,.028,.028),[attach(nodeId(h,j),p),attach(web,center)],{axis:[p,center]});
     }
    }
   }
 }
 // An access ladder is attached to every ring plane and follows the actual taper.
 function faceMid(i,z){return mono?axis(0,z):mid(axis(i,z),axis((i+1)%n,z))}
 const faceDir=i=>rot(theta+(i+.5)*TAU/(mono?c.sector:n));
 const supportAt=(i,j)=>mono?nodeId(0,j):"TIE-"+(i+1)+"-"+index(j);
 const faceBase=(i,j)=>faceMid(i,zz[j]);
 const accessDir=faceDir(0),aa=tangent(accessDir);
 const ladder=z=>mad(faceMid(0,z),accessDir,mono?colRadius(z)+.21:-.16);
 for(let j=0;j<c.bays;j++){
    const a=ladder(zz[j]),b=ladder(zz[j+1]),p=faceBase(0,j),q=faceBase(0,j+1);
    const rods=[bar(p,a,.038)];
    if(j===c.bays-1)rods.push(bar(q,b,.038));
    const L=Math.max(2,Math.round(dist(a,b)/.32));
    for(let k=0;k<L;k++){const t=lerp(a,b,(k+.5)/L);rods.push(rod(mad(t,aa,-.196),mad(t,aa,.196),.012,7))}
    for(let sign of [-1,1]){
      rods.push(bar(mad(a,aa,.19*sign),mad(b,aa,.19*sign),.04,.03),bar(a,mad(a,aa,.19*sign),.024));
      if(j===c.bays-1)rods.push(bar(b,mad(b,aa,.19*sign),.024));
    }
    const ladderLinks=[attach(supportAt(0,j),p)];
    if(j===c.bays-1)ladderLinks.push(attach(supportAt(0,j+1),q));
    else ladderLinks.push(attach("LAD-"+index(j+2),mad(b,aa,.19)));
    part("LAD-"+index(j+1),"ladder",rods,ladderLinks,{bay:j+1});
 }
 // Platforms are open rings with guard rails. Connect their radial members to the shaft.
 // Leave the entire cable-loop and lower antenna assembly above the guard rail.
 const deckDrop=2.86;
 const decks=c.platform?[c.levels[0]-deckDrop]:[];
 if(c.platform===2)decks.push(c.levels.at(-2)-deckDrop);
 for(let k=0;k<decks.length;k++){
   const h=decks[k],rods=[],refs=[],rad=colRadius(h)+.97,nn=mono?12:4*n;
   for(let j=0;j<nn;j++){
    const p=rot(theta+j*TAU/nn),q=rot(theta+(j+1)*TAU/nn);
    for(let t=0;t<6;t++){const rr=rad-.115*t;rods.push(bar(at(p,h,rr),at(q,h,rr),.03,.062))}
    if(j%2===0)rods.push(rod(at(p,h,rad),at(p,h+.98,rad),.019,8));
    for(const l of [.47,.98])rods.push(rod(at(p,h+l,rad),at(q,h+l,rad),.018,8));
   }
   for(let j=0;j<(mono?4:n);j++){
     const p=mono?rot(theta+j*TAU/4):polar(j),b=at(p,h,rad),a=axis(j,h);
     rods.push(bar(a,b,.075,.067),bar(axis(j,h-.72),b,.05));
     refs.push(attach(mainAt(j,h),a));
   }
   part("PLAT-"+(k+1),"deck",rods,refs,{level:h});
 }
 const crown=axis(0,H),collar=part("HEAD","top",rod(crown,up(crown,.15),mono?topR+.02:.117,12),[attach(nodeId(0,c.bays),crown)]);
 part("TIP","tip",rod(up(crown,.1),up(crown,c.tip),.027,10,.012),[attach(collar,up(crown,.12))]);
 const light=mono?crown:axis(1,H);
 part("BEACON","lamp",[rod(light,up(light,.23),.038,10),rod(up(light,.19),up(light,.43),.098,16)],
        [attach(nodeId(mono?0:1,c.bays),light)]);
 // Equipment is built OUT from load-bearing members. The terminal panels never determine a leg.
 const endpoints=[];
 for(let j=0;j<c.levels.length;j++){
  const h=c.levels[j],layer={center:h,panels:[],boxes:[],brackets:[]},face=!!c.faceTop&&j===c.levels.length-1&&!mono;
  layers.push(layer);
  for(let k=0;k<c.sector;k++){
    const leg=mono?0:(k+j)%n,sector=mono?rot(theta+k*TAU/c.sector):face?faceDir(leg):polar(leg),side=tangent(sector);
    const key="L"+(j+1)+"S"+(k+1),tag=kind=>kind+"-"+key;
    const width=c.density===2?.85:0;
    const hostAt=z=>face?faceMid(leg,z):axis(leg,z);
    const radius0=dot(hostAt(h),sector)+(mono?colRadius(h):0);
    const offset=face?.60:(mono?1.32:(c.mount==="post"?1.00:.89))+.18*(r()-.5);
    const R=radius0+offset;
    const mast=z=>at(sector,z,R);
    const arms=[],saddleHeight=Math.min(.91,H-h-.15);
    for(const sign of [-1,1]){
      const z=h+sign*saddleHeight,base=hostAt(z),outer=mast(z);
      const refs=[attach(mainAt(leg,z),axis(leg,z))];
      if(face)refs.push(attach(mainAt(leg+1,z),axis(leg+1,z)));
      const collar=part(tag("COL"+(sign>0?"U":"L")),"collar",face?bar(axis(leg,z),axis(leg+1,z),.066,.062):
             mono?rod(up(base,-.048),up(base,.048),colRadius(z)+.04,18):box(base,[.18,.18,.13],rotateBasis(sector)),refs);
      const shapes=[bar(base,outer,.065,.067),bar(mad(outer,side,-.16-width/2),mad(outer,side,.16+width/2),.061,.06)];
      arms.push(part(tag("BEAM"+(sign>0?"U":"L")),"crossarm",shapes,[attach(collar,base)],{axis:[base,outer],layer:j+1}));
    }
    for(let w=0;w<c.density;w++){
     const offset=(w-.5*(c.density-1))*.85,q=key+"P"+(w+1),pos=z=>mad(mast(z),side,offset);
     const post=part("MST-"+q,"pole",rod(pos(h-1.42),pos(h+1.42),.038,10),
        [attach(arms[0],pos(h-saddleHeight)),attach(arms[1],pos(h+saddleHeight))],{layer:j+1,axis:[pos(h-1.42),pos(h+1.42)]});
     const tilt=(.8+r()*6.2),d=tilt*DEG,axisDir=rot(Math.atan2(sector[1],sector[0])+(r()-.5)*.13),
           normal=add(mul(axisDir,Math.cos(d)),mul(Z,-Math.sin(d))),localUp=add(mul(axisDir,Math.sin(d)),mul(Z,Math.cos(d))),
           tang=tangent(axisDir),L=c.panel*(.976+.046*r()),W=.328+.124*r(),D=.146+.046*r(),
           o=pos(h+(r()-.5)*.11),body=mad(o,axisDir,.24+Math.sin(d)*L/2+D/2);
     const joints=[];
     for(let sign of [-1,1]){
        const v=mad(mad(body,normal,-D/2),localUp,sign*L*.32),p=pos(v[2]);
        const mount=part("CL-"+q+(sign>0?"U":"L"),"bracket",
          [bar(p,v,.036,.074),rod(up(p,-.052),up(p,.052),.061,10),box(mad(v,normal,-.009),[.018,.142,.10],[normal,tang,localUp])],[attach(post,p)],{layer:j+1});
        layer.brackets.push(mount.id);joints.push(attach(mount,v));
     }
     const panel=part("ANT-"+q,"panel",box(body,[D,W,L],[normal,tang,localUp]),joints,
      {layer:j+1,sector:k+1,hang:body[2],azimuth:(Math.atan2(normal[0],normal[1])/DEG+360)%360,tilt,axis:[mad(body,localUp,-L*.5),mad(body,localUp,L*.5)]});
     layer.panels.push(panel.id);
     const onLeg=!mono&&!face&&c.mount==="leg"&&w===0;
     const z=h+.19,base=onLeg?axis(leg,z):pos(z),anchor=onLeg?mainAt(leg,z):post;
     const to=mul(sector,onLeg?1:-1);
     let back=mad(base,to,onLeg?.21:.137);
     const brace=part("RB-"+q,"radio_plate",[bar(base,back,.075,.119),box(mad(back,to,-.014),[.028,.24,.31],rotateBasis(sector))],
           [attach(anchor,base)]);
     const center=mad(back,to,.093);
     const enclosure=part("RR-"+q,"radio",box(center,[.186,.30,.46],rotateBasis(sector)),[attach(brace,back)],{layer:j+1,hang:center[2],onLeg});
     layer.boxes.push(enclosure.id);
     const sign=w===0?-1:1;
     for(let l=0;l<2;l++){
       const start=mad(mad(body,localUp,-L/2),tang,sign*(.037+l*.072));
       const end=mad(up(center,-.23),side,sign*(.073+l*.047));
       const bottom=h-1.59-l*.105,corner=mad(pos(bottom),side,sign*(.252+.046*l));
       const via=mad(corner,sector,-.19);
       const line=roundedPath([start,up(start,bottom-start[2]),corner,via,
                 [end[0],end[1],bottom],end],.095,3);
       const cable=part("JMP-"+q+"-"+l,"jumper",path(line,.0105,7),
              [attach(panel,start,"connected_to"),attach(enclosure,end,"connected_to")],
              {ports:[{instance:panel.id,p:[...start]},{instance:enclosure.id,p:[...end]}],note:"假设的跳线连接与走向，不代表现场端口配对"});
       connect.push([cable.id,panel.id,enclosure.id]);
     }
     endpoints.push(enclosure.id);
    }
  }
 }
 if(c.dish){
    const h=c.levels[0]-3.4-(c.platform?.58:0),d=mono?rot(theta+PI/c.sector):polar(n-1);
    const core=axis(n-1,h),hub=at(d,h,colRadius(h)+.95);
    const arm=part("MW-ARM","crossarm",bar(core,hub,.093),[attach(mainAt(n-1,h),core)]);
    part("DISH","dish",[rod(hub,mad(hub,d,.125),.11,12),rod(mad(hub,d,.105),mad(hub,d,.245),.34,24,.35)],
                  [attach(arm,hub)],{hang:h,normal:d});
 }
 // Continuous vertical bundles, attached to a tray. Their hidden endpoints are not spliced to arbitrary radios.
 const cableFace=mono?1:n-1,normal=mono?rot(theta+148*DEG):faceDir(cableFace),along=tangent(normal);
 const route=z=>mad(faceMid(cableFace,z),normal,mono?colRadius(z)+.138:-.164);
 const high=Math.min(H-.32,c.levels.at(-1)+.52);
 const stations=[h0+.18,...zz.filter(z=>z>h0+.28&&z<high-.1),high];
 const tracks=stations.map(route);
 const tray=[];const connections=[];
 for(let i=0;i<tracks.length;i++){
    const a=tracks[i];
    tray.push(bar(mad(a,along,-.124),mad(a,along,.124),.029));
    if(i>0){
      for(const sign of [-1,1])tray.push(bar(mad(tracks[i-1],along,sign*.115),mad(a,along,sign*.115),.027));
    }
    const j=zz.indexOf(stations[i]);
    if(j>0){
      const o=faceBase(cableFace,j);tray.push(bar(o,a,.029));connections.push(attach(supportAt(cableFace,j),o));
    }
 }
 const rack=part("TRAY","tray",tray,connections);
 for(let k=0;k<c.feed;k++){
   const shift=(k-(c.feed-1)/2)*.037;
   const points=tracks.map((p,j)=>mad(mad(p,along,shift),normal,((j===0||j===tracks.length-1)?0:(mono?.035:-.035))));
   part("FEED-"+(k+1),"feeder",path(points,.0145,8),[attach(rack,points[0]),attach(rack,points.at(-1))],
     {ends:"boundary",ports:[{instance:rack.id,p:[...points[0]]},{instance:rack.id,p:[...points.at(-1)]}],note:"止于走线架的示意线段，隐藏电气去向未配对"});
 }
 // Yard furniture rests on its own slabs. Leave a separate gate on the south face.
 const booth=half-1.48;
 const bays=[[0,-1.45],[0,1.45],[1,1.45],[2,-1.32],[2,1.52],[1,-1.45]];
 for(let j=0;j<c.cabs;j++){
    const [side,t]=bays[j],d=rot(PI*side/2),s=tangent(d),p=mad(at(d,0,booth),s,t),ax=rotateBasis(d);
    let z=.27+1.75+.42*r(),h=z-.27;
    const slab=part("SLAB-"+(j+1),"slab",box(up(p,.135),[1.68,1.97,.27],ax),[attach(yard,p)]);
    const cab=part("CAB-"+(j+1),"cabinet",box(up(p,.27+h/2),[.94,1.25,h],ax),[attach(slab,up(p,.27))]);
    const face=mad(up(p,.27+h/2),d,-.47);
    part("DOOR-"+(j+1),"door",[box(mad(face,d,-.013),[.026,1.14,h-.13],ax),
       box(mad(mad(face,d,-.046),s,.4),[.054,.043,.19],ax)],[attach(cab,face)]);
    if(j<c.canopy){
       const roof=up(p,z+.39),links=[],shapes=[box(roof,[1.78,1.96,.066],ax)];
       for(const k of [-1,1])for(const w of [-1,1]){
         let foot=mad(mad(up(p,.27),d,.68*k),s,.84*w);
         shapes.push(rod(foot,up(foot,z+.12),.028,9));
         links.push(attach(slab,foot));
       }
       part("SHADE-"+(j+1),"awning",shapes,links);
    }
 }
 for(let side=0;side<4;side++){
   const d=rot(side*PI/2),s=tangent(d);
   const ranges=side==3?[[-half,-.8],[-.8,.8],[.8,half]]:[[-half,half]];
   for(let k=0;k<ranges.length;k++){
     const [a,b]=ranges[k],isGate=side==3&&k==1;const shapes=[],links=[];
     const pos=(u,h)=>mad(at(d,h,half-.038),s,u);
     const count=Math.ceil((b-a)/2.35);
     for(let j=0;j<=count;j++){
       if(j===0&&k>0)continue;
       const p=pos(a+(b-a)*j/count,0);shapes.push(bar(p,up(p,2.1),.064));links.push(attach(yard,p))
     }
     for(const z of [.12,1.02,2.02])shapes.push(bar(pos(a,z),pos(b,z),.032));
     const mm=Math.ceil((b-a)/.19);
     for(let j=1;j<mm;j++){const t0=a+(b-a)*j/mm;shapes.push(bar(pos(t0,.12),pos(t0,2.02),.009))}
     if(isGate)shapes.push(bar(pos(a,.12),pos(b,2.02),.028));
     part("EDGE-"+(side+1)+"-"+k,isGate?"gate":"fence",shapes,links,{note:"通透围栏等效竖杆，未复刻真实网孔"});
   }
 }
 const scene={version:"towerlab/1",id:c.id,title:c.title,units:"m",axis:"+Z",origin:"塔脚中心，地坪标高为零",config:c,
   assumptions:"几何与遮挡研究，不作施工、承载或现场飞行依据。方位为本地坐标系，以 +Y 为 0°，顺时针递增。",
   families:spec,layers,nodes,connect,parts,zz,half,steel:H,top:H+c.tip,nominalCenter:(c.levels[0]+c.levels.at(-1))*.5};
 return scene;
}
Object.assign(A,{create,classes});
})(globalThis);
