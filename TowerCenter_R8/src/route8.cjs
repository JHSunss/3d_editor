/* Compact technical timeline. Values are reconciled in history8.py and verify.py. */
const fs=require('node:fs'),path=require('node:path'),{chromium}=require('playwright');
const R=path.resolve(__dirname,'..'),cards=JSON.parse(fs.readFileSync(path.join(R,'report/exhibits.json'),'utf8'));
const scene=cards[0];
const groups=[
 ['01','先找可以迁移的采集规则','能耗与观测覆盖',[
 ['R1','先在一座塔上试着少停几次','用 BIM 检查遮挡和多视角覆盖。BlockR 能减少停点，但删哪些帧取决于当地的设备布局。','144 → 117','单站候选停点数'],
 ['R2','把删帧改成整圈规则','换塔后，改变观测集合的候选都出现了局部损失。每条规则仍要靠飞手标定塔心。','14 / 14','最终变更方案出现退化']
 ]],
 ['02','先在图上认出塔顶主腿','单图找像素位置',[
 ['R3','从直线中找三角形和四边形','把同一机位的 BIM 换成高斯图，成功数大降。许多位置本已找对，分数却没过门槛。','528 → 100','BlockR BIM 与 LeGS 各 576 张'],
 ['R4','保留候选，重做排序和复核','分别检查交叉杆件、重复支撑和竞争轮廓，补回低分好框，再排除屋顶和平行纹理。','38 → 197','同一批 216 张 LeGS 图，R3 对 R4']
 ]],
 ['03','把像素换成米，再让飞手选得更稳','双高度与一次确认',[
 ['R5','用第二张静止图恢复尺度','飞手确认一次。根据实测高差和同一钢梁的缩放量，估算相对位置，不必预先知道塔高。','786 / 807','高差 5 米，已选对时的成功数'],
 ['R6','先估全图运动，再匹配局部钢梁','相机横移会干扰尺度。先从全图估算共同运动，再逐边检查，把 5 次定位超差纠正。','787 → 803','同一批 803 个已选起点，R5 对 R6'],
 ['R7','把一次确认推迟到第二张图之后','上方机位有时能看全首帧截掉的结构。两帧合并为一份列表，选上图也能反推首帧位置。','798 → 855','同一批 864 组全流程，R6 对 R7'],
 ['R8','展示之前，把每个候选都试算一遍','先检查收缩、钢梁和跨帧支持，再排除孤立异常尺度。平均显示框数从 5.00 降到 2.35。','87 → 0','含超差选项的列表，R7 对 R8-B']
 ]]
];
const template=groups.map(([n,t,tag,entries])=>'<section><div class="cap"><b>'+n+'</b><h2>'+t+'</h2><span>'+tag+'</span></div><div class="chain">'+
 entries.map(([k,heading,desc,value,unit])=>'<article><div class="n">'+k+'</div><div class="text"><h3>'+heading+'</h3><p>'+desc+'</p></div><div class="m"><b>'+value+'</b><small>'+unit+'</small></div></article>').join('')+'</div></section>').join('');
const html='<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'+
 '<style>*{box-sizing:border-box;margin:0}body{background:#fff;color:#0f3040;font:20px/1.55 "Microsoft YaHei","Segoe UI",sans-serif;width:1120px}header{height:240px;position:relative;overflow:hidden;background:#0e2d3b;color:white;padding:44px 54px}header svg{position:absolute;inset:0 0 0 auto;width:475px;height:240px}header div{position:relative}header b{font-size:20px;letter-spacing:.11em;color:#81e5ce}h1{font-size:52px;letter-spacing:-.03em;line-height:1.5;margin:10px 0}header p{font-size:20px;color:#cee5e8}main{padding:12px 54px 30px}section{--a:#006e65;--f:#e3f2ee;margin-top:22px}section:first-child{--a:#995022;--f:#fff0e4}section:nth-child(2){--a:#266094;--f:#e9f2fa}.cap{display:flex;gap:18px;align-items:center;padding:9px 17px;color:var(--a);background:var(--f);border-radius:8px}.cap b{font:700 21px "Segoe UI"}.cap h2{font-size:24px;letter-spacing:.01em}.cap span{margin-left:auto;font-size:18px}.chain{padding:0 9px 0 4px}article{display:grid;grid-template-columns:76px 1fr 280px;gap:17px;min-height:135px;align-items:center;position:relative}article+article:before{content:"";position:absolute;left:94px;top:0;right:0;border-top:1px solid #d5e2e1}article:after{content:"";position:absolute;left:36px;top:0;bottom:0;width:2px;background:var(--f);z-index:-1}article:last-child:after{bottom:50%}.n{margin-left:6px;color:white;background:var(--a);border-radius:50%;width:60px;height:60px;display:grid;place-content:center;font:650 27px "Segoe UI"}.text h3{font-size:23px;line-height:1.48;margin-bottom:4px}.text p{font-size:18.5px;line-height:1.57;color:#3f5965}.m{text-align:right}.m b{display:block;color:var(--a);font:700 32px/1.35 "Segoe UI";font-variant-numeric:tabular-nums;letter-spacing:-.02em;white-space:nowrap}.m small{font-size:16px;color:#4d6870}footer{margin:0 54px 30px;border-radius:12px;background:#0e303f;color:white;padding:24px 29px}footer h3{font-size:22px;color:#8cebd5}footer p{margin:10px 0 4px;line-height:1.65;font-size:19px;color:#ecf6f7}footer small{color:#bed5da;font-size:16.5px}.end{padding:0 54px 25px;color:#4b646d;font-size:15.5px;display:flex;justify-content:space-between}</style></head><body>'+
 '<header><svg viewBox="510 146 1000 505" preserveAspectRatio="xMidYMid slice" xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="fade"><stop stop-color="#0e2d3b"/><stop offset=".45" stop-color="#0e2d3b" stop-opacity=".14"/><stop offset="1" stop-color="#0e2d3b" stop-opacity=".03"/></linearGradient></defs><image width="1920" height="1080" href="'+scene.images[0]+'"/><rect x="510" y="146" width="1000" height="505" fill="url(#fade)"/><polygon points="'+scene.ref[0].corners.map(t=>t.join(',')).join(' ')+'" fill="none" stroke="#0c363d" stroke-width="10"/><polygon points="'+scene.ref[0].corners.map(t=>t.join(',')).join(' ')+'" fill="none" stroke="#52ffcd" stroke-width="6" stroke-dasharray="20 12"/></svg>'+
 '<div><b>塔站采集研究　 /　 R1 → R8</b><h1>从四圈航线到一次选框</h1><p>八轮实验怎样把采集问题推进到塔心定位</p></div></header><main>'+template+'</main>'+
 '<footer><h3>怎样读 R8 的结果</h3><p>第二批 864 组中，模拟选对一次后，R7 通过 854 组，R8-B 通过 853 组。已确认的水平误差 P90 从 2.88 厘米变为 3.62 厘米。进步主要来自减少误选后仍会返回错误位置的机会。</p><small>超差指水平误差超过 0.50 米。边缘、共同倾斜与单管塔仍有反例。真人与实飞效果未验证。</small></footer>'+
 '<div class="end"><span>每行按本轮样本和指标比较，不跨行合并分母。原始表与独立验证见 20 页报告。</span><span>2026.12　/　BIM · 3DGS</span></div></body></html>';
(async()=>{
 const b=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 try{
 const p=await b.newPage({viewport:{width:1120,height:1100},deviceScaleFactor:1.5});
 await p.setContent(html,{waitUntil:'load'});
 await p.evaluate(()=>document.fonts.ready);
 const shape=await p.evaluate(()=>[document.body.scrollWidth,document.body.scrollHeight,...Array.from(document.querySelectorAll('.text p')).map(x=>x.offsetHeight)]);
 if(shape[0]!==1120||shape.slice(2).some(n=>n>70))throw Error(JSON.stringify(shape));
 const out=path.join(R,'report','R1-R8演进路线图.png');
 await p.screenshot({path:out,fullPage:true});
 console.log(out,shape,fs.statSync(out).size)
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
