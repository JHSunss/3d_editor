/* One implementation in the worker and in the main-thread fallback. */
(function(A){
"use strict";
function calculation(job,old,notify){
 const {version,config,seed,budget,pose,routes,probes,metric,side}=job;
 const stamp=JSON.stringify([config,seed,budget,probes,metric,side]);
 let cache=old;
 if(!cache||cache.stamp!==stamp){
   notify({version,stage:"装配与连接检查",value:.02});
   const {scene:s,m,audit}=A.generate(config);
   if(!audit.pass)throw Error("生成模型未通过校验");
   notify({version,stage:"建立完整实体的遮挡索引",value:.06});
   const tree=A.makeBVH(m);
   const basis=A.prepareArea(s,m);
   const draw=A.areaDraw(basis,budget,seed,metric);
   notify({version,stage:"抽取独立外形边界点",value:.12});
   const limit=A.extents(basis,seed,side);
   notify({version,stage:"检查 "+probes+" 个外部探针与所有实体",value:.20});
   const mask=A.areaDomain(s,draw,tree,probes);
   cache={stamp,s,mesh:m,tree,draw,limit,mask,banks:basis.weights.banks};
 }
 const {s,tree,draw,limit,mask,banks}=cache,seen=new Map(),out=[];
 for(const [i,r] of routes.entries()){
    const key=JSON.stringify(r);
    if(seen.has(key)){out.push(seen.get(key));continue}
    const score=A.evaluate(s,tree,draw,mask,r,pose,x=>notify({version,value:.30+.65*(i+.75*x)/routes.length,stage:r.id+" · 计算七区视角"}));
    delete score.exposure;
    notify({version,value:.30+.65*(i+.76)/routes.length,stage:r.id+" · 核对设备六边"});
    score.extent=A.checkExtents(s,tree,limit,r,pose);
    score.rigorous=score.strict&&score.extent.all;
    A.infoAreas(score,draw,mask,banks);
    seen.set(key,score);
    out.push(score);
 }
 if(job.compareMetric){
    const basis=A.prepareArea(s,cache.mesh);
    for(const id of ["macro","raw","unit"]){
       if(id===metric){out.push(out[0]);continue}
       notify({version,stage:"以同一航线重算 "+({macro:"外形面积",raw:"真实表面积",unit:"构件等权"})[id],value:.9});
       const alternate=A.areaDraw(basis,budget,seed,id);
       const live=A.areaDomain(s,alternate,tree,probes);
       const score=A.evaluate(s,tree,alternate,live,routes[0],pose);
       A.infoAreas(score,alternate,live,banks);
       delete score.exposure;
       score.extent=out[0].extent;score.rigorous=score.strict&&score.extent.all;
       out.push(score);
    }
 }
 notify({version,out,draw:{P:draw.P,object:draw.object,zone:draw.zone},stamp,byTarget:!!job.compareMetric});
 return cache;
}
A.calculation=calculation;
})(globalThis.Tower);
