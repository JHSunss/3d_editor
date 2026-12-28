<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>R8 · 一次选框的风险复核</title>
<style>@@CSS@@</style></head>
<body>
<header><div class="wrap"><div class="bar"><div class="row brand"><svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M2 11V2H11M21 2H30V11M30 21V30H21M11 30H2V21M16 6L26 24H6Z"/><circle cx="16" cy="19" r="2"/></svg>塔站采集研究　/　R8</div>
<nav><a href="#main">对照</a><a href="#example">图像回放</a><a href="#angle">姿态</a><a href="#stream">图传</a><a href="#path">演进路线</a></nav></div>
<div class="bar" id="intro"><div><h1>飞手点到其他框，会发生什么？</h1>
<p>两张静止俯视图，共用一次选择。R8 在显示前复核匹配和轮廓，始终保留人工跳过。</p></div>
<div class="row"><a class="button pale" href="飞手盲测.html">试选 60 组图对 ↗</a><a class="button pale secondary" href="@@PDF@@">阅读演进报告 ↗</a></div></div></div></header>
<main class="wrap">
<section id="main">
<div class="bar"><div class="row"><span class="number">01</span><h2>同一批图，逐项比较</h2></div><a class="sub" href="#terms">怎样算成功</a></div>
<div class="bar filters"><div id="scenario" class="tabs"></div><select id="group" aria-label="成像来源或塔型"></select></div>
<p id="condition" class="sub"></p>
<div id="kpis" class="card stats"></div>
<div class="note" id="headline" aria-live="polite"></div>
<div class="card"><div class="bar"><h3>每一步都保留分母</h3><span class="sub">R8-A 为初版，R8-B 增加跨帧尺度复核</span></div>
<div class="scroll" id="full"></div>
<div id="overlap" class="bar"></div>
<div id="track"></div>
<p class="sub" id="explain"></p>
<details id="terms"><summary>口径和现场假设</summary>
<ul><li>本页全部结果来自离线仿真。一个起点对应一组图片。四种常规成像来自两套 BIM 和 BlockR 的两份 3DGS。每批 864 组对应 216 个机位，不等于 864 个独立站点。</li>
<li>有框指列表中至少一个框与真实主腿围框同形，中心和至少 n−1 个参考角点可见，角点均方根误差不超过 20 厘米。仿真飞手选第一个合格框。算法不能读取参考坐标。</li>
<li>全流程成功要求确认后水平误差不超过 0.50 米。缺框、拒判、超差都计失败。P90 统计全部已确认结果，包含确认后的超差。只有 R5 及之后的双高度试验输出局部米制偏移。</li>
<li>含超差选项指逐个点选时，至少有一项能让算法确认超过半米误差的位置。实际误选概率未知。另行统计确认了错误边数的情形。各项可能重合。</li></ul></details>
</div>
<article class="card"><h3 id="splitTitle">按图像来源检查</h3><div id="breakdown" class="scroll"></div><div id="controls" class="warn"></div></article>
</section>
<section id="example"><div class="bar"><div class="row"><span class="number">02</span><h2>从原图追踪一个决定</h2></div><div class="row"><button id="prev" aria-label="上一例">←</button><select id="pick" aria-label="示例选择"></select><button id="next" aria-label="下一例">→</button></div></div>
<p class="sub">13 组案例独立于上方筛选。切换版本，再点一个候选，检查它会给出怎样的位置。案例包含第一批反例和不适用的场景。</p>
<div class="card" id="player">
<div class="bar"><div class="tabs" id="version"></div><div class="stack"><label><input type="checkbox" id="refs" checked>显示参考几何</label><div class="tabs" id="zoom"></div></div></div>
<div class="bar" id="caption"></div>
<div class="duo"><div class="view"><div class="bar"><b><i class="dot lower"></i>首帧</b><small id="low"></small></div><canvas width="1440" height="810" id="first" aria-label="首帧图像"></canvas></div>
<div class="view"><div class="bar"><b><i class="dot higher"></i>上方机位</b><small id="high"></small></div><canvas width="1440" height="810" id="upper" aria-label="第二次曝光"></canvas></div></div>
<div class="bar legend"><span class="tiny">实线是该图的显示选项。青色虚线是真值，只在复盘时使用。</span><span class="tiny" id="held"></span></div>
<div class="row" id="options"></div><div id="outcome" aria-live="polite"></div>
<div class="scroll" id="tableChoices"></div>
<p id="review" class="note"></p>
</div></section>
<section id="dose"><div class="bar"><div class="row"><span class="number">03</span><h2>减少选项，还是选得更好？</h2></div></div>
<div class="duo">
<article class="card"><h3>只截短原列表</h3><p class="sub">先按 R7 原顺序保留前几项。再把每组长度截到与 R8-B 相同。使用第二批 864 组。</p><div class="scroll" id="budget"></div><p class="note" id="budgetTip"></p></article>
<article class="card"><h3>改变“选对”的标准</h3><p class="sub">同一批候选，调节角点误差门槛或改用轮廓交并比。其他可见性条件不变。</p><div class="scroll" id="clicks"></div><p class="note">选圆心附近的大轮廓，中心有时仍然很准。几何合格、目标类型和位置超差需要分别看。</p></article>
</div>
<article class="card"><h3>围绕两处已知失败位置重新成像</h3>
<p class="sub">原问题来自 5406 和一个四腿钢管塔模型。围绕每个锚点，三档扰动各 48 组。这些是同一场景的局部回归，单列计数。</p><div id="nearby" class="scroll"></div><p class="sub" id="nearNote"></p>
<details><summary>试验分支　/　同一高度有多项支持时再复核一次</summary>
<p class="sub">B 版在上面这组关联视图中仍有 10 组含超差选项。我另加了一条可以关闭的多框复核，只有孤立高峰偏离原始首选、画面完整、至少三项分布在两帧并支持另一尺度时才检查。下表全部换用后来抽取的样本，默认 B 版没有改动。</p>
<div class="scroll" id="extended"></div></details></article></section>
<section id="angle">
<div class="bar"><div class="row"><span class="number">04</span><h2>镜头没有朝正下方时</h2></div><div class="tabs" id="angleVersion"></div></div>
<article class="card">
<p>第二次曝光若将朝向调转约 180°，有机会借相机的旋转轴估计铅垂方向。前提是偏差固定在相机上，实际转轴接近铅垂。两幅图都在静止时曝光。</p>
<div class="scroll" id="angles"></div><p class="warn" id="angleTip"></p>
<details><summary>为什么按地面方向固定时会失败？</summary>
<p class="sub">同一个镜头的偏差随相机调转，会在地面坐标中改变方向。若偏差固定在地面方向，两幅图会一起指偏。即使图像之间能很好对齐，也不能单靠相对匹配测得真实铅垂。外部参考对照模拟 0.15° 的误差，尚未验证硬件能否提供。</p>
<div id="angles2" class="scroll"></div></details>
</article>
<article class="card"><div class="bar"><h3>输入的高差偏了多少？</h3><button id="resetBias">回到零误差</button></div>
<p class="sub">锁住第一批中已确认的匹配和判据，只改变输入高差。以下为代数敏感性分析，不模拟额外图像变化。</p>
<div class="row slider"><span>−25 cm</span><input id="bias" type="range" aria-label="高差读数偏差，厘米" min="-25" max="25" step="1" value="0"><span>+25 cm</span><b id="reading"></b></div>
<div class="scroll" id="biasRows"></div><p id="biasNote" class="note"></p></article>
</section>
<section id="stream"><div class="bar"><div class="row"><span class="number">05</span><h2>改用低分辨率图传会怎样？</h2></div>
<select id="qualityGroup" aria-label="输入画质分组"><option value="all">全部图像</option><option value="BIM">BIM 合计</option><option value="3DGS">3DGS 合计</option></select></div>
<article class="card">
<p class="sub" id="qualityInfo"></p>
<div class="pictures" id="qualityPictures"></div>
<p id="qualityCaption" class="tiny"></p>
<div id="quality" class="scroll"></div>
<p class="note" id="qualityNote"></p>
</article></section>
<section id="path">
<div class="row"><span class="number">06</span><h2>从 R1 到 R8 的研究路线</h2></div>
<article class="card"><div class="bar"><h3>回到同一批 864 组照片</h3><div class="row"><a class="button" href="report/R1-R8演进路线图.png">路线长图 ↗</a><a class="button" href="@@WEB@@">图文版 ↗</a><a class="button primary" href="@@PDF@@">完整 PDF ↗</a></div></div>
<p class="sub">R1、R2 研究航线能耗。下表从 R3 开始，用第一批同机位输入复查定位版本。单图只能输出像素坐标，评分器知道真实高差后才可换算厘米。B 版已看过第一批反例。</p>
<div class="scroll" id="earlier"></div>
<div class="sub" id="timing"></div><p class="note">先做真人选框和实拍回放，保留人工复核。双图估算的是相机附近的局部位置，绝对经纬度和手机计算速度仍需实测。没有飞行控制接口。</p></article>
</section></main>
<footer class="wrap bar"><span>塔站采集研究　/　R8　·　离线报告</span><div class="row"><a href="飞手盲测.html">去试选</a><a href="#main">返回开头 ↑</a></div></footer>
<script>const data=@@JSON@@;
@@JS@@
</script></body></html>
