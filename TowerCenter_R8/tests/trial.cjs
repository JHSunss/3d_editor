/* Interface tests use scripted choices only. Nothing here is pilot evidence. */
const {chromium}=require('playwright'),path=require('node:path'),fs=require('node:fs');
const {pathToFileURL}=require('node:url');
const html=path.resolve(process.argv[2]||'飞手盲测.html'),folder=path.resolve(process.argv[3]||'logs/web');
fs.mkdirSync(folder,{recursive:true});
const check=(v,t)=>{if(!v)throw Error(t)};
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 try{
 for(const width of [1440,390,320]){
  const t=await browser.newPage({viewport:{width,height:width>800?1160:900},acceptDownloads:true}),errors=[];
  t.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())});t.on('pageerror',e=>errors.push(String(e)));
  await t.goto(pathToFileURL(html).href);
  const ready=()=>t.waitForFunction(()=>typeof pics!=='undefined'&&pics.length===2&&pics.every(z=>z.complete&&z.naturalWidth),{},{timeout:7500});
  const go=async j=>{await t.evaluate(n=>navigate(n),j);await ready()};
  const click=k=>t.locator(k).click({timeout:4500});
  const text=k=>t.locator(k).innerText();
  await ready();const meta=await t.evaluate(()=>({local,n:bank.length,cases:bank.map(z=>z.kind||'local'),w:document.body.scrollWidth}));
  check(meta.w<=width+1,'overflow '+meta.w+' '+width);
  await t.screenshot({path:path.join(folder,(meta.local?'own':'practice')+width+'.png')});
  await click('[data-scale="1"]');await click('#overlay');await click('#overlay');
  if(meta.local){
   check(meta.n===1&&!await t.isVisible('#go')&&!await t.isVisible('#nav'),'private mode');
   await click('#choices button:first-child');
   check((await text('#result')).includes('本机计算结果')||(await text('#result')).includes('未确认位置'),'local feedback')
  }else{
   check(meta.n===60&&new Set(meta.cases).size===3,'fixed study');
   const balance=await t.evaluate(()=>[bank.filter(z=>z.fold===0).length,bank.filter(z=>z.fold===1).length]);
   check(balance[0]===30&&balance[1]===30,'balance');
   await click('[data-form="1"]');check(await t.evaluate(()=>form===1),'switch');
   const hit=await t.evaluate(()=>bank.findIndex(z=>z.menus[version(z)].some(x=>x.eligible&&x.accepted)));
   await go(hit);
   const k=await t.evaluate(()=>menu().findIndex(x=>x.eligible&&x.accepted)+1);
   await click('[data-choice="'+k+'"]');
   await t.locator('#none').dispatchEvent('click');check(await t.evaluate(r=>slot().choice===r,k),'one selection');
   check(!(await text('#result')).includes('几何')&&!(await t.isVisible('#summary'))&&await t.isDisabled('#save'),'answer hidden');
   check(await t.isDisabled('[data-form="0"]'),'form lock');
   await click('#unseen');await ready();check(await t.evaluate(()=>!slot()),'skip to unanswered');
   for(const kind of ['empty','pole']){await go(meta.cases.indexOf(kind));await click('#none')}
   t.once('dialog',d=>d.dismiss());await click('#finish');check(!await t.isVisible('#summary'),'cancel');
   t.once('dialog',d=>d.accept());await click('#finish');check(await t.isVisible('#summary')&&await t.evaluate(()=>answers.size===3),'submit');
   await go(hit);check((await text('#result')).includes('符合几何标准')&&!!(await text('#localChoice')),'answer released');
   const untried=await t.evaluate(()=>bank.findIndex((z,j)=>!answers.has(j)));await go(untried);await t.evaluate(()=>choose(0));check(await t.evaluate(()=>answers.size===3),'cannot edit');
  }
  const download=t.waitForEvent('download');await click('#save');
  const file=await download,csv=fs.readFileSync(await file.path(),'utf8').trim().split(/\r?\n/);
  check(csv.length===(meta.local?2:4),'export');
  t.once('dialog',d=>d.accept());await click('#reset');await ready();
  check(await t.evaluate(()=>!submitted&&answers.size===0),'reset');
  if(!meta.local&&width===1440){
   for(const f of [0,1]){
    await click('[data-form="'+f+'"]');
    for(let j=0;j<60;j++){
     await go(j);
     const properties=await t.evaluate(()=>{
      const m=menu(),n=m.findIndex(q=>q.eligible)+1;
      choose(n);
      return [m.length,version(item()),document.body.scrollWidth,document.querySelectorAll('#choices canvas').length]
     });
     check(properties[0]===properties[3]&&properties[0]<=(properties[1]==='r7'?5:4)&&properties[2]<=width+1,'menu '+j);
    }
    check(!await t.isVisible('#summary')&&await t.isDisabled('#save'),'no early feedback at end');
    await click('#finish');
    check((await text('#summaryTitle')).includes('60')&&!/NaN|undefined/.test(await text('#tally')),'summary');
    const out= t.waitForEvent('download');await click('#save');
    await (await out).saveAs(path.join(folder,'scripted_only_'+f+'.csv'));
    t.once('dialog',d=>d.accept());await click('#reset');await ready()
   }
  }
  check(!errors.length&&!/NaN|undefined|Infinity/.test(await text('body')),'JS/network errors '+errors.join(','));
  console.log(meta.local?'private':'exercise',width,'OK',meta.n);
  await t.close()
 }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
