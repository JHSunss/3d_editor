# 交给评测机器的执行 Prompt

请在指定机器上完成 LeGS ROI 五个版本的 16 场景集中评测，并在每个任务结束时更新预设的离线 HTML。你负责盘点、验证、训练、评价、归档和复核。保留已有结果，不新增第六个算法，不把单场景先导结论当成新成绩。

## 先读与确认

1. 进入下载包内含 `train.py`、`suite.py` 和 `dashboard/index.html` 的 **LeGS 目录**，先读 `README.md`、`BENCH16.md` 和 `DASHBOARD.md`。当前为独立研究分支。不要运行仓库根目录其他项目。
2. 检查可写区、指定 GPU、磁盘余量、CUDA、Torch、编译器、官方 Inria 工程、ROI 评估器、LPIPS 和 U-Net 权重。只读访问原片及 Stage1，不改同事目录，不抢卡，不停止他人的进程。所有临时目录、运行卡、缓存、图像和模型留在自己的可写区。逐任务保留磁盘余量，不要先排满所有卡再查空间。
3. P0 必须确认每景原图路径、唯一的官方 Stage1 路径、注册图数、镜头模型、EXIF GPS 和真实航圈或预先同意的代理分组。若匹配关系、评估口径、替代 Stage1 或权限有歧义，明确列出需要确认的项。不要猜测和覆盖。
4. 有既存 `manifest/` 时先读 `status.json`、`index.html` 和各 `run_card.json`，核对运行中的进程、提交号、环境和 MD5。不要重做冻结、重训已通过任务或覆盖失败目录。固定同一版代码。ZIP 部署时另外记录提供的 Git 提交号和文件摘要。

## 研究问题与协议

- 目标是塔区和设备真实细节的提升。以 ROI-SSIM、ROI-LPIPS、ROI-PSNR、MASK-PSNR 及固定窗口观感共同判断，兼顾全图和成本。逐个查看天线、线缆、支架、接头、屋檐的轮廓、断裂、重影及模糊。不要按单个平均 PSNR 定输赢。
- 五版均为 Stage2。模式 A 共享官方 Stage1。唯一主分母为相同场景、分辨率、划分和种子的官方 Inria 3DGS 30k。官方入口为 `--method official`。先在 tower1、tower3 做完两次正式官方基线并确认量级，再铺开 16 个基线。
- 主协议固定 30,000 步、`--resolution 2 --eval --llffhold 8`、seed 0、单卡独占和 `--half-xy 2.0` 评价。官方阈值 0.0002。LeGS 双阈值 0.0001 / 0.0004，叠加 v1 软框策略，差异必须报告。各版本均从独立稀疏初始化开始。严禁混入 7k、其他分辨率、其他种子或测试图监督。
- 模式 A 顺序为 **v1 → v4 → v2 → v3 → v5**。同一版本先完成前两组合计 10 景，再跑海外 6 景。主表共 96 个任务，16 个官方和 80 个方法。算力受限时也要保留所有未运行项，并明确现阶段覆盖范围。
- 模式 B 仅共享一套独立 Stage1 链路校验。若有替代 Stage1，在四个约定代表场景使用原封不动的官方 Stage2，单独列出上游指标和新视角差值。若无替代 Stage1，写明不适用。另选两个预先确定的代表场景做 seed 0、1、2 复测，主表仅放 0。若官方入口不支持非零种子，先解决可比性，不得仅修改记录值。

## 执行与写入

约定 `P` 是已验证的 Python 绝对路径，`W` 是本次可写工作区，`RUN` 是固定研究目录，`OFF` 是官方工程目录，`ROI` 是可运行 `python -m roi_metrics` 的工作目录，`PHOTO` 是本场景评价照片目录。将这些变量解析成实际路径。先读取 README 的构建步骤，在隔离环境做 CPU 测试和 GPU 合成测试。保留日志，合成测试不得进入正式表。

只在首次运行生成 `$W/scenarios.tsv`。按 examples/scenarios.example.tsv 写入 16 个已核实的场景。先核查每个航圈 CSV 只含训练图，检查相机排序、真实 GPS 与分组适用性。缺数据如实记录，禁止对缺 GPS 的场景静默换方法。首次冻结并生成空看板。

```bash
"$P" -B suite.py freeze --root "$RUN" --scenarios "$W/scenarios.tsv"
"$P" -B dashboard.py --candidates "$RUN"
"$P" -B suite.py report --root "$RUN"
```

若冻结报告阻塞，先看 `manifest/status.json`。单独为每个冲突项说明原因，能汇总的状态也应写进看板。在查看任何模型画质之前，从留出 GT 确定同一批对照窗口，按 DASHBOARD.md 写入 `$RUN/review.tsv`，再次执行 report 锁定窗口。每景优先一个有代表性的窗口，屋顶站用可辨结构。无可靠目标时省略并记录原因。训练不得读取窗口坐标。

每个任务单独确定 S、METHOD、PHOTO 和获准 GPU 编号，核对空闲后执行。METHOD 必须是 official、v1、v4、v2、v3、v5 之一。每次切换场景重新设置下列变量。

```bash
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES="$GPU" PYTHONDONTWRITEBYTECODE=1
df -h "$RUN"
nvidia-smi -i "$GPU"
REF="$RUN/baseline/$S"
if [ "$METHOD" = official ]; then
    OUT="$REF"
    EXTRA=()
else
    OUT="$RUN/modeA/$METHOD/$S"
    EXTRA=(--baseline "$REF")
fi
"$P" -B run_one.py --method "$METHOD" --seed 0 --manifest "$RUN/manifest/$S" \
  --out "$OUT" --official "$OFF" --roi-project "$ROI" --roi-photos "$PHOTO" "${EXTRA[@]}"
```

核对输出的 `model/test/ours_30000/{gt,renders}`、`model/cfg_args`、最终 PLY、运行卡和评价 JSON。第一份官方结果出来后按 **实际文件和字段** 设置 `$W/fields.json`，全研究共用，不能照抄模板虚构路径。若 MASK-PSNR 需要单独调用 U-Net，用冻结的权重与掩码协议完成，并写到当前模型目录。检查评价区域和有效像素是否可比，保留每景证据。外部 ROI 工具若会跟随不同 PLY 重新估框，先冻结相同的评价区再比较。

每个任务完成后执行下面一条命令，缺字段时也要保留其错误记录。补齐已有模型的外部指标后，重跑 finish 即可，不要因此重训。多个 GPU 可以同时完成，Linux 版汇总使用文件锁。

```bash
"$P" -B finish.py --root "$RUN" --scenario "$S" --method "$METHOD" --fields "$W/fields.json"
```

每批启动后、失败、暂停或重连后，用 `"$P" -B suite.py report --root "$RUN"` 刷新快照。更新 `$RUN/observations.tsv` 的复跑次数、观察与处理，按需追加单独的 `repeats.csv` 和 `modeB.csv` 后刷新。不要手改 HTML 中的数字。原始运行卡是主记录，HTML 和 CSV 由程序生成。程序不主动监控 GPU 或自动填写未知指标。

## 交付验收

1. 打开 `$RUN/index.html`。逐组核对已验证数、运行中、待补项和失败项，检查 16 行及官方与五个版本共 6 列。切换“Δ Inria”和“Δ v1”。分组比较先查看按版本配对，再按仅共同完成的样本比较，不给未覆盖组下结论。
2. 在“画质复核”滑动对照同一留出图，核对 GT 与左右版本及像素坐标。先验证 `results/review_cache/` 和 HTML 中的图像可用，再按既有授权归档大产物。不要删除唯一原始证据。通过 `index.json` 和评分文件回读核实结果，确保离开服务器也能双击 HTML 查看。
3. `results/results.csv` 应有 96 条主记录。记录 3 组的均值、中位数、配对胜场数、相对官方差值，单列异常与未跑原因、复跑次数、两景种子方差以及已执行的模式 B。对耗时和高斯数达到组内同版本中位数两倍的样本复核。汇报训练峰值显存、模型大小及渲染耗时口径。
4. 在 `results/report_draft.md` 基础上另写 `$RUN/report.md`，补入环境、冻结快照哈希、命令、权重版本、2 到 4 个有代表性的对照窗口及反例，说明哪些组改善、哪些退步、哪些证据仍不足。提供最终推荐和限制。将 `index.html`、`index.json`、`results/results.csv`、`report.md`、清单与运行卡放在用户指定的私有交付目录。不要将现场数据、快照或结果发到公开仓库。
