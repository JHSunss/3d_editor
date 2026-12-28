/* Geometry-only STEP/IFC4 and GLB exchange. One product per semantic component. */
(function(G){
"use strict";
const A=G.Tower, alphabet="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$";
function quoted(s){
 let text="",run="";
 const flush=()=>{if(run)text+="\\X2\\"+run+"\\X0\\";run=""};
 for(let i=0;i<s.length;i++){
   const k=s.charCodeAt(i);
   if(k>126||k<32||k===92){run+=k.toString(16).padStart(4,"0").toUpperCase()}
   else{flush();text+=s[i]==="'"?"''":s[i]}
 }
 flush();return "'"+text+"'";
}
function ifc(scene,m){
 const fmt=t=>{if(!Number.isFinite(t))throw Error("几何数值无效");return t.toFixed(7).replace(/0+$/,"")};
 // Namespace IFC identities by both the scenario and the seed, including matched twins.
 let namespace=(scene.config.seed+77233)>>>0;
 for(let j=0;j<scene.id.length;j++)namespace=(Math.imul(namespace,16777619)^scene.id.charCodeAt(j))>>>0;
 const lines=[],ids=new Map(),seq=A.random(namespace),seen=new Set();
 const emit=(type,...fields)=>{const index="#"+(lines.length+1);lines.push(index+"="+type.toUpperCase()+"("+fields.join(",")+");");return index};
 const q=quoted, idslist=a=>"("+a.join(",")+")";
 function guid(){
   let s;do{s=String(Math.floor(4*seq()));for(let k=1;k<22;k++)s+=alphabet[Math.floor(64*seq())]}while(seen.has(s));seen.add(s);return q(s)
 }
 const origin=emit("IfcCartesianPoint","(0.,0.,0.)"),axis=emit("IfcAxis2Placement3D",origin,"$","$");
 const ctx=emit("IfcGeometricRepresentationContext","$","'Model'",3,"1.E-6",axis,"$");
 const unit=emit("IfcSIUnit","*",".LENGTHUNIT.","$",".METRE."),unitSet=emit("IfcUnitAssignment",idslist([unit]));
 const project=emit("IfcProject",guid(),"$",q("TowerOrbit "+scene.id),"$","$","$","$",idslist([ctx]),unitSet);
 const place=emit("IfcLocalPlacement","$",axis);
 const site=emit("IfcSite",guid(),"$",q(scene.title),q(scene.assumptions),"$",place,"$","$",".ELEMENT.","$","$","$","$","$");
 emit("IfcRelAggregates",guid(),"$","$","$",project,idslist([site]));
 const childLoc=emit("IfcLocalPlacement",place,axis);
 function properties(id,title,info){
   const ps=[];
   for(const [key,value] of Object.entries(info)){
      if(value===undefined||value===null||value==="")continue;
      let v=typeof value==="string"?"IFCTEXT("+q(value)+")":typeof value==="boolean"?"IFCBOOLEAN("+(value?".T.":".F.")+")":"IFCREAL("+fmt(value)+")";
      ps.push(emit("IFCPROPERTYSINGLEVALUE",q(key),"$",v,"$"));
   }
   const set=emit("IfcPropertySet",guid(),"$",q(title),"$",idslist(ps));
   emit("IfcRelDefinesByProperties",guid(),"$","$","$",idslist([id]),set);
 }
 properties(site,"TowerLab_Site",{SteelHeight_m:scene.steel,TipHeight_m:scene.top,Family:scene.config.type,Seed:scene.config.seed,DataSource:"Synthetic",Reference:scene.origin});
 for(let i=0;i<scene.parts.length;i++){
   const p=scene.parts[i],v=[],f=[];
   for(let j=m.vo[i];j<m.vo[i+1];j++)v.push("("+fmt(m.V[3*j])+","+fmt(m.V[3*j+1])+","+fmt(m.V[3*j+2])+")");
   const base=m.vo[i]-1;
   for(let j=m.fo[i];j<m.fo[i+1];j++)f.push("("+(m.F[3*j]-base)+","+(m.F[3*j+1]-base)+","+(m.F[3*j+2]-base)+")");
   const pl=emit("IfcCartesianPointList3D",idslist(v));
   const surface=emit("IfcTriangulatedFaceSet",pl,"$",".T.",idslist(f),"$");
   const body=emit("IfcShapeRepresentation",ctx,"'Body'","'Tessellation'",idslist([surface]));
   const shape=emit("IfcProductDefinitionShape","$","$",idslist([body]));
   const item=emit(p.ifc,guid(),"$",q(p.id+" · "+p.label),q(p.note),q(p.kind),childLoc,shape,q(p.id),".NOTDEFINED.");
   ids.set(p.id,item);
   properties(item,"TowerLab_Component",{InstanceID:p.id,Zone:A.zones[p.zone],Source:p.evidence.join(","),Assumed:true,
       HostIDs:p.links.map(x=>x.host).join(","),Attachment_m:p.links.map(x=>x.p.map(y=>A.round(y,5)).join(",")).join("|"),
       WidthX_m:p.dimensions[0],DepthY_m:p.dimensions[1],HeightZ_m:p.dimensions[2],MountCenter_m:p.hang,Tilt_deg:p.tilt,Azimuth_deg:p.azimuth});
 }
 emit("IfcRelContainedInSpatialStructure",guid(),"$","$","$",idslist([...ids.values()]),site);
 for(const p of scene.parts){
    const unique=new Set();
    for(const l of p.links){
      if(unique.has(l.host))continue;unique.add(l.host);
      if(!ids.has(l.host))throw Error("缺少关联构件 "+l.host);
      emit("IfcRelConnectsElements",guid(),"$",q(l.role),"$","$",ids.get(l.host),ids.get(p.id));
    }
 }
 return ["ISO-10303-21;","HEADER;","FILE_DESCRIPTION(('TowerOrbit R8 geometric simulation, IFC4 tessellation'),'2;1');",
    "FILE_NAME("+q(scene.id+".ifc")+",'2026-12-27T00:00:00',('TowerOrbit'),('Geometry Lab'),'TowerOrbit R8','TowerOrbit R8','Simulation');",
    "FILE_SCHEMA(('IFC4'));","ENDSEC;","DATA;",...lines,"ENDSEC;","END-ISO-10303-21;",""].join("\n");
}
function glb(s,m){
 const doc={asset:{version:"2.0",generator:"TowerOrbit R8 geometry lab"},extensionsUsed:["KHR_materials_unlit"],
     scene:0,scenes:[{name:s.id,nodes:[]}],nodes:[],meshes:[],accessors:[],bufferViews:[],buffers:[],
     materials:A.palette.map((hex,i)=>({name:A.labels[i],doubleSided:true,extensions:{KHR_materials_unlit:{}},
          pbrMetallicRoughness:{baseColorFactor:[1,3,5].map(k=>Math.pow(parseInt(hex.slice(k,k+2),16)/255,2.2)).concat(1),metallicFactor:0,roughnessFactor:1}}))};
 let total=0;const banks=[];
 function append(a,kind,type,element,min,max){
    const id=doc.bufferViews.length;banks.push(a);
    doc.bufferViews.push({buffer:0,byteOffset:total,byteLength:a.byteLength,target:kind});total+=a.byteLength;
    doc.accessors.push({bufferView:id,componentType:element,count:a.length/(type==="VEC3"?3:1),type,min,max});return id;
 }
 for(let i=0;i<s.parts.length;i++){
    const p=s.parts[i],v=new Float32Array(3*(m.vo[i+1]-m.vo[i])),f=new Uint32Array(3*(m.fo[i+1]-m.fo[i])),bb=A.AABB();
    for(let j=0;j<v.length;j+=3){
      const o=j+m.vo[i]*3;v[j]=m.V[o];v[j+1]=m.V[o+2];v[j+2]=-m.V[o+1];A.expand(bb,[v[j],v[j+1],v[j+2]]);
    }
    for(let j=0;j<f.length;j++)f[j]=m.F[j+3*m.fo[i]]-m.vo[i];
    const pos=append(v,34962,"VEC3",5126,bb.slice(0,3),bb.slice(3)),ind=append(f,34963,"SCALAR",5125);
    doc.meshes.push({name:p.id,primitives:[{attributes:{POSITION:pos},indices:ind,mode:4,material:p.zone}]});
    doc.nodes.push({name:p.id,mesh:i,extras:{category:p.kind,zone:A.zones[p.zone],assumed:true,hostIDs:p.links.map(l=>l.host),label:p.label}});
    doc.scenes[0].nodes.push(i);
 }
 doc.buffers.push({byteLength:total});
 const bytes=new TextEncoder().encode(JSON.stringify(doc)),pad=(bytes.length+3)&~3;
 const size=28+pad+total,out=new Uint8Array(size),dv=new DataView(out.buffer);
 const u=(o,k)=>dv.setUint32(o,k,true);
 u(0,0x46546c67);u(4,2);u(8,size);u(12,pad);u(16,0x4e4f534a);out.fill(32,20,20+pad);out.set(bytes,20);
 u(20+pad,total);u(24+pad,0x004e4942);
 let pos=28+pad;for(const a of banks){out.set(new Uint8Array(a.buffer,a.byteOffset,a.byteLength),pos);pos+=a.byteLength}
 return out;
}
function structured(s){
 const objects=s.parts.map(({id,kind,links,evidence,...o})=>({instance_id:id,category:kind,...o,evidence,topology:links}));
 return {version:s.version,scene_id:s.id,units:s.units,coordinate_system:{up:s.axis,origin:s.origin,heading:"设备方位由本地 +Y 顺时针起算。整体旋转、相机起始角和偏心方向按 +X 逆时针起算。"},
          sources:{template:s.families.source,catalog:"TowerOrbit R8 / rules/evidence.json",evidence_status:"全部合成，尺寸与拓扑属于仿真设定"},
          generation:s.config,assumptions:s.assumptions,objects,layers:s.layers,
          relations:s.parts.flatMap(p=>p.links.map(l=>({subject:p.id,predicate:l.role,object:l.host,anchor_m:l.p}))),
          unknowns:["未核验地下基础、节点详图、受力与机电配置","电缆只表示遮挡和端点，不提供真实电气拓扑"]};
}
Object.assign(A,{ifc,glb,structured});
})(globalThis);
