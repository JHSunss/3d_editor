/* New, independently parameterized tower layouts for R8. Use the established generator
 * and its geometric audit. No evaluation result is visible at generation.
 */
'use strict';
const fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'..'),orbit=path.join(root,'..','TowerOrbit_R5');
const A=require(path.join(orbit,'src/kernel.js'));require(path.join(orbit,'src/export.js'));
const labels=['A3','A4','T3','T4','M1'];
const reserved=new Set();
for(const file of ['holdout','detail_new','uncertain']){
 for(const row of JSON.parse(fs.readFileSync(path.join(orbit,'data',file+'.json'),'utf8')))reserved.add(row.config.seed)
}
const folders=[],log=[],all=[];
for(let j=0;j<24;j++)for(const [i,type] of labels.entries()){
 const id='V8-'+type+'-'+String(j+1).padStart(2,'0');
 const seed=8217371+j*2617+i*127;
 if(reserved.has(seed))throw Error('Repeated layout '+seed);
 reserved.add(seed);
 const rng=A.random(seed+8197);
 const H=+(24+(j%6+rng())*6).toFixed(2);
 const levels=1+(j+i)%3;
 const center=H*(.51+.45*rng()),cabs=2+Math.floor(rng()*5);
 const cfg=A.sampleConfig(type,H,center,levels,seed,(j+i)%4===0?2:1,cabs);
 cfg.id=id;cfg.detail=(Math.floor(j/6)+i)%2===0;
 const {scene,m,audit}=A.generate(cfg);
 if(!audit.pass)throw Error('QA failed '+id+' '+JSON.stringify(audit).slice(0,800));
 const dir=path.join(root,'cache','layouts',id);
 const files=[['structured_scene.json',JSON.stringify(A.structured(scene))],
              ['parameters.json',JSON.stringify(scene.config)],[id+'.glb',A.glb(scene,m)]];
 fs.mkdirSync(dir,{recursive:true});
 for(const [name,content] of files)fs.writeFileSync(path.join(dir,name),content);
 all.push(scene.config);log.push([id,type,seed,H,levels,cabs,cfg.detail?1:0].join(','));
 if(all.length%20===0)console.log(all.length,'new layouts passed mesh audit');
}
if(all.length!==120)throw Error('layout count');
const list=path.join(root,'design','layouts.json'),body=JSON.stringify(all,null,1);
if(fs.existsSync(list)&&fs.readFileSync(list,'utf8')!==body)throw Error('Layout parameters changed');
fs.writeFileSync(list,body);
console.log('120 new structures, 24 per family');
