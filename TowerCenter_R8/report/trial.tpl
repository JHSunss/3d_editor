<!doctype html>
<html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>塔顶围框 · R8</title><style>@@STYLE@@</style></head>
<body><header><div class="wrap">
<div class="bar"><div class="row brand"><svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M2 11V2H11M21 2H30V11M30 21V30H21M11 30H2V21M16 6L26 24H6Z"/><circle cx="16" cy="17" r="2"/></svg>塔站采集研究　/　R8</div>
<nav><a href="index.html" id="go">实验报告</a><a href="#tips">操作说明</a></nav></div>
<h1 id="title">两次静止曝光，一次选框</h1>
<p>请找出围住塔顶主腿的承重钢架。留意外圈平台、天线横杆和远处的屋顶。没有可信的三边或四边围框时，请选“都不是”。</p></div></header>
<main class="wrap">
<div class="bar" id="bar">
 <div id="nav" class="row"><button id="prev">← 上一组</button><b id="step"></b><button id="next" class="primary">下一组 →</button><span class="meter"><b id="progress"></b></span></div>
 <div class="row" id="form"><span class="sub">题本</span><div class="tabs" id="sessionChoice"><button data-form="0">甲</button><button data-form="1">乙</button></div></div>
 <div class="row"><label><input type="checkbox" id="overlay" checked>显示围框</label>
 <div id="zoom" class="tabs"><button data-scale="0">全图</button><button data-scale="1">看局部</button></div></div>
</div>
<div id="intro" class="note"></div>
<article class="card" id="panel">
 <div class="duo">
 <div class="view"><div class="bar"><b><i class="dot lower"></i>首帧</b><small id="cap0"></small></div><canvas id="left" width="1440" height="810" aria-label="较低机位"></canvas></div>
 <div class="view"><div class="bar"><b><i class="dot higher"></i>上方机位</b><small id="cap1"></small></div><canvas id="right" width="1440" height="810" aria-label="较高机位"></canvas></div>
 </div>
 <div class="bar" id="heading"><h3 id="choiceTitle">候选围框</h3><span class="sub" id="guide"></span></div>
 <div id="choices"></div>
 <div id="result" class="note" aria-live="polite"></div>
 <div class="scroll" id="localChoice"></div>
</article>
<div id="decision" class="card bar">
 <b id="count"></b><div class="row"><button id="unseen">下一道未答</button><button id="finish" class="primary">交卷看结果</button>
 <button id="save">导出本机记录</button><button id="reset">重新开始</button></div>
</div>
<div class="card" id="summary" hidden>
 <div class="bar"><h3>本轮结果</h3><span class="sub" id="summaryTitle"></span></div>
 <div class="scroll" id="tally"></div><p class="sub">只有已答题计入。没有几何合格围框的题，跳过才是正确判断。定位通过要求格构塔、选对、算法确认且水平误差不超过 0.50 米。误选后输出另计，即使位置碰巧准确也属于误选。</p>
 <p class="note" id="after"></p></div>
<article class="card sub" id="tips"><h3>操作说明</h3>
 <ol><li>两个高度共享选项。橙色框来自较低机位，蓝色框来自上方机位。悬停或键盘聚焦小图可在对应画面中单独检查。点按即确认。</li>
 <li id="scope"></li><li id="scope2"></li><li>坐标表示沿对齐画面向右和向下的水平偏移，单位为米。图像本身无法证明铅垂方向或目标身份。界面没有飞控接口。</li>
 <li>本页离线运行。选择只保存在当前页面，刷新会清空。导出会保存本机 CSV 文件。</li></ol>
</article>
</main><footer class="wrap">R8　·　离线研究工具　/　未连接无人机</footer>
<script>const payload=@@DATA@@;
@@CODE@@
</script></body></html>
