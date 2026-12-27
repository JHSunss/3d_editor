const {chromium}=require('playwright'),fs=require('node:fs');
const {pathToFileURL}=require('node:url'),{resolve}=require('node:path');
const path=resolve(process.argv[2]||'index.html'),dir=resolve(process.argv[3]||'logs/web');
fs.mkdirSync(dir,{recursive:true});
function check(x,why){if(!x)throw Error(why)}
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 try{
  for(const w of [1440,390,320]){
   const page=await browser.newPage({viewport:{width:w,height:w>=920?1000:870}});
   const errors=[];page.on('pageerror',err=>{errors.push(String(err));console.log('error',String(err))});
   page.on('request',req=>{if(/^https?:/.test(req.url()))errors.push(req.url())});
   await page.goto(pathToFileURL(path).href);
   const loaded=async()=>page.waitForFunction(()=>typeof photos!='undefined'&&photos.length===2&&photos.every(x=>x.complete&&x.naturalWidth===1152),{},{timeout:6500});
   await loaded();
   const text=id=>page.locator('#'+id).innerText();
   const tap=async(key,value)=>page.locator('#'+key+' button[data-id="'+value+'"]').click();
   const size=await page.evaluate(()=>[document.body.scrollWidth,document.documentElement.clientWidth,db.cases.length]);
   check(size[0]<=size[1]+1&&size[2]>=12,'layout or gallery '+size);
   const n=await page.evaluate(()=>get('r6','all').hit);
   check((await text('kpis')).includes(n+' / '),'headline');
   await page.screenshot({path:dir+'/main'+w+'.png'});
   if(w===1440){
     await page.locator('#frames').screenshot({path:dir+'/review.png'});
     await page.locator('#stress').screenshot({path:dir+'/stress.png'});
   }
   for(const group of ['bim','gs','b','f','v','t','all']){
       await tap('view',group);
       check((await text('pairText')).includes('厘米'),'view '+group)
   }
   await tap('den','all');check((await text('kpis')).includes(' / 864'),'denominator');
   await tap('batch','old');await tap('den','selected');
   check((await text('kpis')).includes('806 / 807'),'regression 2');
   await tap('dz','5');check((await text('kpis')).includes('797 / 807'),'regression 5');
   await tap('batch','fresh');await tap('dz','2');
   check((await text('frameResult')).includes('超差')&&(await text('frameResult')).includes('通过'),'known repair');
   await tap('zoom','full');await tap('algo','r5');check((await text('secondText')).includes('R5'),'earlier fit');
   if(w===1440)await page.locator('#frames').screenshot({path:dir+'/previous.png'});
   await tap('algo','truth');await tap('algo','r6');
   await page.locator('#lines').uncheck();await page.locator('#truth').uncheck();
   await page.locator('#lines').check();await page.locator('#truth').check();
   const old=await text('trial');
   await page.locator('#ratio').focus();await page.keyboard.press('ArrowLeft');
   check(old!==await text('trial'),'interactive scale');
   await page.locator('#curve').click({position:{x:80,y:25}});
   check((await text('secondText')).includes('滑动试算'),'profile click');
   await page.locator('#next').click();await loaded();await page.locator('#prev').click();await loaded();
   if(w===1440){
     for(let j=0;j<size[2];j++){
        await page.locator('#sample').selectOption(String(j));await loaded();
        check(!(await text('frameResult')).includes('NaN'),'trial '+j);
     }
   }
   const validation=await page.evaluate(()=>{
     const fail=[];
     for(const batch of ['fresh','old'])for(const view of ['all','b','f','v','t','bim','gs'])for(const den of ['all','selected'])for(const dz of ['2','5']){
      Object.assign(state,{batch,view,den,dz});dashboard();
      const body=document.body.innerText;
      if(/NaN|undefined|Infinity|\[object/.test(body))fail.push([batch,view,den,dz]);
      if(document.body.scrollWidth>document.documentElement.clientWidth+1)fail.push('width '+view)
     }
     return fail
   });
   check(!validation.length&&!errors.length,'runtime '+JSON.stringify([errors,validation]));
   console.log('OK',w,size,'UI states 56','network errors',errors.length);
   await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
