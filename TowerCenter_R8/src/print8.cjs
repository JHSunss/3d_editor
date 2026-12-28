/* Print precisely the self-contained illustrated Chinese HTML. */
const fs=require('node:fs'),{chromium}=require('playwright'),path=require('node:path');
const {pathToFileURL}=require('node:url');
const root=path.resolve(__dirname,'..'),draft=process.argv.includes('--draft');
const dir=path.join(root,'tmp','pdfs');fs.mkdirSync(dir,{recursive:true});
const base=draft?path.join(dir,'preview'):path.join(root,'output','pdf','从四圈航线到一次选框_R1-R8');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 try{
 const page=await browser.newPage({viewport:{width:1060,height:1300}});
 const warnings=[];page.on('request',r=>{if(/^https?:/.test(r.url()))warnings.push(r.url())});page.on('pageerror',e=>warnings.push(String(e)));
 await page.emulateMedia({media:'print'});
 await page.goto(pathToFileURL(base+'.html').href,{waitUntil:'load'});
 await page.evaluate(()=>document.fonts.ready);
 const check=await page.evaluate(()=>{
  const rect=x=>x.getBoundingClientRect();
  return [...document.querySelectorAll('section.page')].map((s,j)=>{
    const footer=s.querySelector('footer'),flow=s.querySelector('.flow'),head=s.querySelector('h2');
    const z=rect(s),f=footer?rect(footer):z;
    const elements=flow?[...flow.children].map(rect):[];
    const space=elements.length?Math.round(f.top-elements.at(-1).bottom):0;
    return {n:j+1,title:head?.innerText||'封面',remaining:space,
       heights:elements.map(d=>Math.round(d.height)),headline:head?Math.round(rect(head).height):0,
       width:s.scrollWidth-s.clientWidth,h:s.scrollHeight-s.clientHeight,
       body:flow?flow.scrollHeight-flow.clientHeight:0}
  })
 });
 fs.writeFileSync(path.join(dir,'layout.json'),JSON.stringify(check,null,1));
 for(const r of check)console.log(r.n,r.remaining,r.width,r.h,r.body,r.headline,r.heights.join(','),r.title);
 if(!draft&&(check.some(q=>q.n>1&&(q.remaining<9||q.width>1||q.h>1))||warnings.length))throw Error('Layout check failed '+warnings.join(' '));
 await page.pdf({path:base+'.pdf',printBackground:true,preferCSSPageSize:true,displayHeaderFooter:false,tagged:true,outline:true});
 console.log('Printed',check.length,fs.statSync(base+'.pdf').size,'bytes',base);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
