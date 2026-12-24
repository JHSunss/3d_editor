# 看板与数据归档

## 先分清三个文件

| 文件 | 用途 |
|---|---|
| [dashboard/index.html](dashboard/index.html) | 代码包内的空白看板。含匿名场景占位符，支持直接双击和导入快照 |
| `$RUN/index.html` | 从运行卡写出的成品。浏览器离线显示全部汇总结果和已保存的局部图 |
| `$RUN/index.json` | 同一份数据快照。可以在旧看板上点“导入快照”，或把文件直接拖入页面，再点“保存 HTML” |

主表在 `$RUN/results/results.csv`。页面打开的是当次快照，浏览器不会自动读服务器文件。执行刷新命令后重新打开生成的 HTML 或刷新已打开的文件。导入只替换浏览器中的视图，不会回写服务器或覆盖历史数据。页面不连接外网。

## 1. 建立主目录

按 [BENCH16.md](BENCH16.md) 初始化变量和快照。若已冻结，只需读取。场景表 `scenarios.tsv` 的必选列为 `scenario, group, photos, stage1, flights`，用制表符分隔。可另加 `group_label` 填中文组名，每组统一。组编号为 tower、roof、overseas，数量 4、6、6。不要直接运行模板中的占位路径。

```text
$RUN/
├── manifest/
│   ├── scenarios.tsv   stage1_md5.tsv   protocol.json   status.json
│   └── <scene>/    manifest.json   test_index.json   train_views.json   stage1_md5.tsv   protocol.json
├── baseline/<scene>/            run_card.json   model/   *.log
├── modeA/<version>/<scene>/    run_card.json   model/   *.log
├── review.tsv             可选，提前冻结的 GT 局部窗口
├── observations.tsv       可选，观察与复跑次数
├── repeats.csv            可选，主表以外的种子
├── modeB.csv              可选，替代 Stage1 校验
├── results/
│   ├── results.csv   report_draft.md
│   └── review_cache/   review.sha256
├── index.json
├── index.html
└── report.md             最终分析由评测人员或 Agent 另写
```

运行卡记录执行事实。每次汇总读取同一套目录。不要只把数字贴进 results.csv 后执行 report，这会从运行卡重新生成主表。已有独立 CSV 时请使用第 5 节的单独导入入口。

## 2. 固定 GT 窗口

```bash
"$P" -B dashboard.py --candidates "$RUN"
```

该命令根据冻结测试划分导出 `review_candidates.tsv`，列出原图名、半分辨率尺寸、测试序号 PNG。只在首次选择窗口时执行一次。参考 [review.example.tsv](examples/review.example.tsv)，每景优先一个代表性设备或屋面结构。只看 GT 按相同原则选窗，不看方法结果。选择 2 到 4 个需要重点展示的失败或改善案例时，不修改预先确定的坐标。

| review.tsv 列 | 含义 |
|---|---|
| scenario | 与场景表完全一致 |
| image | test_index.json 中的原始留出图文件名，含扩展名。不是编号 PNG |
| label | 例如天线边缘、接头、屋面轮廓。不要把未知结构标成已确认目标 |
| x、y | 在本次半分辨率 GT 上，从左上角起算的零基整数坐标 |
| w、h | 裁剪宽高，建议 256 到 384 像素，单边最多 768。不得越界 |

列顺序必须为 `scenario image label x y w h`，用制表符分隔。总计最多 64 个窗口，内嵌的 PNG 原始字节总量最多 64 MiB。为减少跨机复制量，建议先为每景选 1 个 320 × 256 的局部窗口。大窗口另做补充报告。

```bash
"$P" -B suite.py report --root "$RUN"
```

首次存在 review.tsv 时锁定 SHA256。后续按相同索引从 `model/test/ours_30000/{gt,renders}` 提取无损 PNG，检查窗口尺寸、同窗口 GT 像素和已存渲染。缓存键包含清单、窗口定义和运行卡摘要。换运行卡不会误用旧模型的裁剪。原始渲染归档后可从缓存重复生成报告。找不到有效图像时在异常页提示。锁定后若确实要改窗，在新目录出独立报告，保留旧版。局部窗口是定性证据，不能用其 PSNR 替代三维 ROI 分数。

## 3. 每完成一项怎样登记

```bash
# 先执行 BENCH16.md 的 run_one.py，再补齐外部掩码链路的结果
"$P" -B finish.py --root "$RUN" --scenario "$S" --method "$METHOD" --fields "$W/fields.json"
# 运行中、暂停、失败或补充记录后，可随时重新汇总
"$P" -B suite.py report --root "$RUN"
```

`finish.py` 调用 collect 校验七项指标及效率字段，再刷新整套汇总。默认不会训练、重新渲染或重试。外部工具未生成 MASK-PSNR 时保留 `await_metrics`，将真实结果放到本模型下按原映射补齐后再执行。发生训练或评价退出错误时状态为 `failed`，保留日志、先诊断原因。已通过的运行不能用另一套字段映射覆盖。

- **实验总览** 可以切换 13 项指标、实测值、相对官方或 v1 的差值。只有同一场景的对照和目标都通过时才会显示增益。对照列保留实际值。点格子可读运行卡摘要。
- **分组比较** 默认按版本独立配对。固定公平子集时选“仅共同完成”。每个场景一票，按方法减对照计算，LPIPS 下降才是改善。各组条长按本组最大绝对差值缩放。胜场不包含平局。
- **画质复核** 同时呈现真实 GT、左右两版及对应场景的 ROI 指标。拖动分界线或键盘操作滑杆，点击缩略图换右图。
- **异常与复跑** 包括未完成记录、失败、阻塞、缺项、极端耗时和点数。运行中指最后一次写入的状态，重连后还要核实实际进程。没有记录不等于失败。
- **填报说明** 可查看更新命令及导出当前 JSON。只在授权范围内传递结果。即使未嵌入照片，运行记录也可能包含本地路径或设备标识。

## 4. 可选附表

- 参照 [observations.example.tsv](examples/observations.example.tsv) 写入观察表。每一组场景和方法只有一行，字段为 `scenario method retries finding action`，用制表符分隔。记录重试次数、肉眼观察、失败原因与处置，不要将猜测写成测量。
- repeats.csv 与主表采用完全相同的 29 个字段，仅记录 seed 1 和 2。主表中的 seed 0 不能重复。要求相同 Stage1 摘要、场景和主协议。三次齐全后展示算术均值和样本标准差，缺次给出提示。
- modeB.csv 也用 29 列。mode 填 B，method 填独立的 Stage1 方法标识，附该快照 MD5。reg_rate 为 0 到 1 的比例，同时填写 sparse_points、reproj_px、sfm_min、全图和 ROI PSNR，可选 gps_residual_m。位姿替代指标及视场变动填入 notes 和报告。该表仅校验上游流程，不进入 96 项或五版排名。

## 5. 在没有工作目录的机器导入

```bash
# 只有场景名单时先制作带真实场景名的空白报告
"$P" -B dashboard.py --empty --layout "$W/scenarios.tsv" --out "$W/empty.html"
# 只有主表时做数值报告，缺行按未开始补齐
"$P" -B dashboard.py --csv "$RUN/results/results.csv" --layout "$W/scenarios.tsv" --out "$W/numbers.html"
```

浏览器直接导入 CSV 时应为完整 96 行，包含每个场景的一条 official 基线和五条 A。仍在陆续整理时，用上述 Python 入口配完整布局，可接收部分行。要求 `baseline/official`、`A/v1..v5`，种子 0、resolution 2、iters 30000。成功行须有 32 位十六进制的 stage1_md5、有限值和合法的 dilution。缺少同场景官方分母、重复主行、混入其他协议时拒绝导入。失败行不得补造指标。独立 CSV 只能验证表内一致性，无法核验原运行卡和原始快照。

```text
group,scenario,mode,method,stage1_src,stage1_md5,resolution,iters,seed,psnr,ssim,lpips,roi_psnr,roi_ssim,roi_lpips,mask_psnr,dilution,gaussians,train_min,peak_mem_gb,model_mb,render_s_per_frame,reg_rate,sparse_points,reproj_px,sfm_min,gps_residual_m,status,notes
```

status 使用 `ok`、`running`、`not_run`、`failed`、`blocked`、`invalid`、`paused` 或 `await_metrics`。主表中的 render_s_per_frame 以秒计，页面换算为毫秒。高斯点数由整数换算成万。所有按钮都可在断网时使用。
