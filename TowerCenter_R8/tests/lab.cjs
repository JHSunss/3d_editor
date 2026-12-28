const fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url');
const {chromium}=require('playwright');
const input=path.resolve(process.argv[2]||'index.html'),folder=path.resolve(process.argv[3]||'logs/web');
fs.mkdirSync(folder,{recursive:true});
const check=(ok,t)=>{if(!ok)throw Error(t)};
(async()=>{
 const b=await chromium.launch({headless:true,channel:'chrome',args:['--disable-gpu']});
 try{
 for(const width of [1440,390,320]){
 const page=await b.newPage({viewport:{width,height:width>800?1020:900}});
 const errors=[];
 page.on('pageerror',e=>{errors.push(String(e));console.log(e.message)});
 page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())});
 await page.goto(pathToFileURL(input).href);
 const ready=()=>page.waitForFunction(()=>typeof images!=='undefined'&&images.length===2&&images.every(x=>x.complete&&x.naturalWidth>0),{},{timeout:8000});
 const txt=k=>page.locator('#'+k).innerText();
 const click=(id,k)=>page.locator('#'+id+' button[data-k="'+k+'"]').click({timeout:4500});
 await ready();
 check((await txt('kpis')).includes('87 → 0')&&(await txt('kpis')).includes('853 / 864'),'confirmation stats');
 await page.screenshot({path:path.join(folder,'lab'+width+'.png')});
 await page.locator('#player').screenshot({path:path.join(folder,'viewer'+width+'.png')});
 await click('scenario','main');
 await page.selectOption('#group','f');check((await txt('kpis')).includes('72 → 0'),'5406');
 await click('scenario','transfer');check((await txt('controls')).includes('94'),'negative examples');
 await click('scenario','border');check((await txt('kpis')).includes('122 → 2'),'border');
 const trial=await page.evaluate(()=>{
   const errors=[];
   for(const key of Object.keys(stages)){
    config.scenario=key;groups();
    for(const k of groupKeys()){
     config.group=k;dashboard();
     if(document.body.scrollWidth>document.documentElement.clientWidth+1)errors.push('overflow '+key+' '+k+' '+document.body.scrollWidth);
     if(/NaN|undefined|Infinity|\[object/.test(document.body.innerText))errors.push('invalid numbers '+key+' '+k)
    }
   }
   return errors
 });
 check(!trial.length,trial.join(','));
 const examples=await page.evaluate(()=>data.examples.length);check(examples===13,'sample count');
 for(let j=0;j<examples;j++){
  await page.selectOption('#pick',String(j));await ready();
  const issues=await page.evaluate(()=>{
   const notes=[];
   for(const v of ['r7','r8','r8b']){
    config.version=v;config.selected=0;active();showDecision();
    const m=display();
    if(m.length>(v==='r7'?5:4))notes.push('button count');
    for(let j=0;j<m.length;j++){
       config.selected=j;showDecision();
       if(/undefined|NaN|Infinity/.test(document.getElementById('player').innerText))notes.push('bad card');
       if(document.body.scrollWidth>document.documentElement.clientWidth+1)notes.push('case overflow');
    }
   }
   return notes
  });
  check(!issues.length,issues.join());
  if(j===4){await click('version','r7');await page.locator('#options button').nth(1).click();check((await txt('outcome')).includes('39.09'),'wrong button')}
  if(j===5){await click('version','r8');check((await txt('outcome')).includes('80.2'),'isolated peak');await click('version','r8b');check((await txt('outcome')).includes('0.20')||(await txt('outcome')).includes('0.21'),'correction')}
 }
 await page.locator('#next').click();await ready();await click('zoom','full');
 await page.locator('#refs').uncheck();await page.locator('#prev').click();await ready();
 await click('angleVersion','r7');await click('angleVersion','r8b');check((await txt('angleTip')).includes('24 次'),'world-fixed counterexample');
 await page.locator('#bias').focus();await page.keyboard.press('End');
 check((await txt('reading')).includes('25 cm'),'bias');await page.locator('#resetBias').click();
 check((await txt('biasRows')).includes('3.54'),'reset');
 check((await page.locator('#extended').textContent()).includes('281')&&(await txt('timing')).includes('2.11'),'extra control or timing');
 check((await txt('nearby')).includes('275')&&(await txt('budget')).includes('828'),'diagnostics');
 for(const group of ['BIM','3DGS','all']){
   await page.selectOption('#qualityGroup',group);
   check((await txt('quality')).includes(group==='all'?'/ 144':'/ 72'),'preview denominator');
   const state=await page.evaluate(()=>[document.body.scrollWidth,Array.from(document.querySelectorAll('#qualityPictures img')).map(x=>x.naturalWidth)]);
   check(state[0]<=width+1&&state[1].length===4&&state[1].every(n=>n===304),'preview picture sizes');
 }
 if(width===1440)await page.locator('#stream').screenshot({path:path.join(folder,'downsample.png')});
 check(!errors.length,'runtime '+errors.join(' '));
 console.log('Lab offline',width,'all filters, choices, biases and photos OK');
 await page.close()
 }
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
