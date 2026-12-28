/* Template family and ranges are modelling assumptions, not engineering design limits. */
(function(G){
"use strict";
const A=G.Tower,{clamp,round,random}=A;
const families={
 A3:{n:3,form:"angle",name:"三腿角钢塔",source:"BlockR 分段与挂装，近似重建"},
 A4:{n:4,form:"angle",name:"四腿角钢塔",source:"5406 相对收分与二次腹杆，绝对尺度假定"},
 T3:{n:3,form:"tube",name:"三腿钢管塔",source:"自立塔构型资料，尺寸为仿真假设"},
 T4:{n:4,form:"tube",name:"四腿钢管塔",source:"自立塔构型资料，尺寸为仿真假设"},
 M1:{n:1,form:"mono",name:"锥形单管塔",source:"分节法兰单管塔构型，尺寸为仿真假设"}
};
const catalog=[
 {id:"S01",title:"三角塔 · 高低两层",type:"A3",H:30.18,tip:2.55,base:3.11,neck:1.67,straight:1,bays:11,pad:.84,
  az:30,levels:[24.72,27.98],panel:2.6,density:1,sector:3,cabs:4,canopy:1,platform:0,feed:2,dish:1,mount:"post",seed:173,faceTop:true},
 {id:"S02",title:"四角塔 · 上部密网",type:"A4",H:36.11,tip:1.62,base:4.30,neck:.858,straight:.856,bays:26,pad:.32,
  az:45,levels:[32.25,35.22],panel:2.27,density:1,sector:3,cabs:3,canopy:2,platform:0,feed:3,dish:1,mount:"leg",seed:5406,refined:true},
 {id:"S03",title:"单管塔 · 紧凑站",type:"M1",H:24,tip:1.8,base:1.02,neck:.34,straight:1,bays:4,pad:.52,
  az:8,levels:[21.4],panel:2.10,density:1,sector:3,cabs:2,canopy:0,platform:0,feed:1,dish:0,mount:"post",seed:221},
 {id:"S04",title:"三管塔 · 侧挂平台",type:"T3",H:38,tip:2.1,base:4.4,neck:1.35,straight:.89,bays:15,pad:.62,
  az:13,levels:[25.2,32,35.7],panel:2.44,density:1,sector:3,cabs:4,canopy:2,platform:1,feed:3,dish:1,mount:"post",seed:719},
 {id:"S05",title:"四管塔 · 分散挂载",type:"T4",H:48,tip:2.4,base:5.25,neck:1.18,straight:.9,bays:18,pad:.65,
  az:47,levels:[27.5,35.5,44.5],panel:2.1,density:1,sector:4,cabs:5,canopy:1,platform:1,feed:3,dish:1,mount:"leg",seed:2031},
 {id:"S06",title:"高塔 · 多层并排天线",type:"A4",H:56,tip:2.6,base:6.1,neck:1.23,straight:.92,bays:24,pad:.6,
  az:6,levels:[32,40,47,53.8],panel:2.5,density:2,sector:3,cabs:6,canopy:3,platform:2,feed:4,dish:1,mount:"post",seed:1151,refined:true},
 {id:"S07",title:"单管塔 · 双层挑臂",type:"M1",H:33,tip:2.25,base:1.25,neck:.44,straight:1,bays:5,pad:.57,
  az:41,levels:[23.8,30.5],panel:2.24,density:2,sector:3,cabs:3,canopy:2,platform:1,feed:2,dish:1,mount:"post",seed:8241},
 {id:"S08",title:"低塔 · 棚顶遮挡",type:"A3",H:22,tip:1.8,base:2.7,neck:1.19,straight:.91,bays:10,pad:.54,
  az:68,levels:[15.4,19.5],panel:2.38,density:1,sector:3,cabs:6,canopy:5,platform:0,feed:2,dish:0,mount:"leg",seed:698},
 {id:"S09",title:"同高对照 · 上部集中",type:"T3",H:45,tip:2,base:4.6,neck:1.45,straight:.91,bays:18,pad:.65,
  az:27,levels:[38.8,42.4],panel:2.28,density:1,sector:3,cabs:4,canopy:2,platform:0,feed:3,dish:0,mount:"post",seed:4711},
 {id:"S10",title:"同高对照 · 中部集中",type:"T3",H:45,tip:2,base:4.6,neck:1.45,straight:.91,bays:18,pad:.65,
  az:27,levels:[26.8,30.4],panel:2.28,density:1,sector:3,cabs:4,canopy:2,platform:0,feed:3,dish:0,mount:"post",seed:4711}
];
function preset(id){return JSON.parse(JSON.stringify(catalog.find(c=>c.id===id)||catalog[0]))}
function config(input){
 const c=JSON.parse(JSON.stringify(input));
 const fail=msg=>{throw Error(msg)};
 if(!Object.hasOwn(families,c.type))fail("请选择已登记的塔型");
 const mono=c.type==="M1";
 const lim=(k,a,b,integer=false)=>{const x=c[k];if(typeof x!=="number"||!Number.isFinite(x)||x<a||x>b||(integer&&!Number.isInteger(x)))fail(k+" 范围 "+a+" 至 "+b+(integer?"，请使用整数":""))};
 lim("H",20,64); lim("tip",1.3,4);lim("pad",.25,1);
 lim("base",mono?.68:2.2,mono?1.9:7.8);lim("neck",mono?.21:.75,mono?.62:2.1);
 if(c.neck>=c.base)fail("顶部尺度必须小于底部尺度");
 lim("straight",.72,1);lim("bays",mono?3:6,mono?10:34,true);
 lim("az",-360,360);lim("density",1,2,true);lim("sector",2,mono?4:families[c.type].n,true);
 lim("cabs",1,6,true);lim("canopy",0,c.cabs,true);lim("platform",0,2,true);lim("feed",1,5,true);lim("dish",0,1,true);lim("seed",1,2147483646,true);
 lim("panel",1.45,2.7);
 if(!["leg","post"].includes(c.mount))fail("挂装类别无效");
 if(!Array.isArray(c.levels)||!c.levels.length||c.levels.length>4)fail("支持一至四个挂装层");
 for(let i=0;i<c.levels.length;i++){
  const z=c.levels[i];
  if(typeof z!=="number"||!Number.isFinite(z)||z<8||z>c.H-.8)fail("挂高超出可建模范围");
  if(i&&z-c.levels[i-1]<Math.max(2.94,c.panel+.48)-1e-8)fail("层高需递增，当前模板层间距至少 "+round(Math.max(2.94,c.panel+.48),2)+" 米");
 }
 if(c.platform===2&&(c.levels.length<3||c.levels.at(-2)-c.levels.at(-3)<4.9))fail("双平台需至少三层，倒数第二层与其下层间距需达到 4.9 米");
 if(c.dish&&c.levels[0]<10)fail("微波天线所在层过低，请升高设备层或关闭微波天线");
 if(!/^[a-zA-Z0-9_-]{1,48}$/.test(c.id))fail("场景编号仅限字母、数字、横线和下划线");
 if(typeof c.title!=="string"||c.title.length>80)fail("场景名称无效");
 return c;
}
function sampleConfig(type,H,center,levels,seed,density=1,cabs=4){
 const rng=random(seed+7351),mono=type==="M1",num=families[type].n;
 const c=preset(({A3:"S01",A4:"S02",T3:"S04",T4:"S05",M1:"S03"})[type]);
 const spacing=round(Math.min(3.38+1.9*rng(),(H-10.08)/Math.max(levels-1,1)));
 const l=clamp(center,Math.min(10.3,H-1.6-(levels-1)*spacing)+(levels-1)*spacing/2,H-1.6-(levels-1)*spacing/2);
 c.levels=Array.from({length:levels},(_,j)=>round(l+(j-(levels-1)/2)*spacing,3));
 Object.assign(c,{H,seed,density,cabs,az:round(360*rng(),2),tip:round(1.6+1.3*rng(),2),
  base:round(mono?.7+H*.014:clamp(1.6+H*(.062+.019*rng()),2.3,7.6),2),
  neck:round(mono?.31+.1*rng():.98+.57*rng(),2),straight:mono?1:round(.83+.17*rng()),
  bays:Math.round(H/(mono?6.6:2.4)),pad:round(.4+.37*rng(),2),panel:round(1.9+.67*rng(),2),sector:num===4&&rng()>.57?4:3,
  canopy:Math.floor((cabs+1)*rng()),platform:rng()>.58?1:0,dish:Number(rng()>.51),feed:2+Math.floor(2*rng()),
  mount:mono||rng()>.47?"post":"leg",refined:!mono&&rng()>.46,faceTop:false});
 if(c.levels[0]<10)c.dish=0;
 c.id="P"+seed;c.title=families[type].name+" "+H+" 米";
 return config(c);
}
Object.assign(A,{families,catalog,preset,config,sampleConfig});
})(globalThis);
