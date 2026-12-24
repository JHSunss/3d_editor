# 16 场景基准接入

请同时阅读 [看板与数据归档](DASHBOARD.md)。每景的官方基线与五版完成后都用 `finish.py` 触发同一份报告的更新。

## 比较对象和边界

**模式 A 是主任务。** 每个场景固定同一份只读 Stage1、同一套训练与测试图、同一套评价区域。先用 `--method official` 直接执行指定官方工程的训练、渲染与全图评价，再依次评测 v1、v4、v2、v3、v5。主种子共 16 个官方基线和 80 个方法任务。关闭所有 ROI 代码后仍使用 LeGS 会保留其学习策略，不能充当官方基线。本项目的官方分支完全绕开 LeGS。

**模式 B 单独校验。** 这五版没有替换 SfM、位姿或去畸变，只需共享一次 Stage1 校验。若另有待测 Stage1，选第一座塔、第一座屋顶站、一个海外站和一个低纹理场景，以替换后的快照搭配相同官方工程，另存注册率、稀疏点数、重投影误差、SfM 耗时、GPS 对齐或 RPE/ATE 及有效视场。没有替代 Stage1 时记录不适用。不要将 A 的结果复制到 B。仓库不提供另一个 SfM 算法，主表只汇总模式 A 和官方基线。

| 项目 | 冻结值与差异 |
|---|---|
| 主协议 | 30,000 步，`--eval --llffhold 8 --resolution 2`，seed 0，单卡独占 |
| 官方基线 | 官方工程的标准入口及默认超参，`densify_grad_threshold=0.0002` |
| 五个版本 | LeGS 的 `grad_thresh=0.0001` 和 `grad_abs_thresh=0.0004`，间隔 100，奖励延迟 50，`mult=0.5`，默认优化器，图像存 CPU |
| v1 共用策略 | 第 3,000 和 7,000 步仅从本次模型中心与训练相机估软框。跨组可见时梯度门槛最多降至一半，早期低透明度保护随软权重增加 |
| v2 | 10 个策略视角，前后反馈复用相同覆盖图，归一化前最高相对权重 3 |
| v3 | 两组以上支持，EMA 更新率 0.35，塔区内重分配系数 0.50 |
| v4 | 3,100 到 14,900 步，每轮最多 4,096 个父点。原始和 7 个额外分裂布局，以及克隆、保留选项。联合检查失败时保留本轮原提案 |
| v5 | 在 3,050、7,050、14,950 步选图，10×10×20 网格，细节、覆盖增量、方向互补的系数为 0.30、0.40、0.30。每 100 步替换 25 个位置，共 6,725 个位置 |
| 评测 | 全图由同一官方 `metrics.py` 评分。外部 ROI 固定 `--half-xy 2.0`，再运行相同的语义掩码评估。训练软框和评测框各自独立 |
| 附加试验 | 两个预先选定的代表场景各用 0、1、2 三个种子。主表只收 0。其他种子分目录，使用同 seed 官方分母，报告均值和标准差 |
| 高分辨率 | 单独立项核对真实输出宽高。本分支的 `-1` 可能触发自动缩小，主协议拒绝覆盖 `-r 2`。不要用标志名推断 4K |

## P0 · 先盘点

确认目标机器上的 16 个源目录、每景预处理版本、原片与去畸变图之间的对应关系、GPU 占用、磁盘余量及官方入口。所有清单、缓存、代码和输出均放在自己的可写目录。不要在同事目录运行安装、创建 PLY、修改权限或清理文件。运行器不会分配 GPU 或停止其他用户的程序。

1. 安装和自检按 [README.md](README.md) 执行。在裸机目录解压时，工作区应与源码和快照目录分开。
2. 复制 [scenarios.example.tsv](examples/scenarios.example.tsv) 到自己的工作区。每行填实际场景名、组、原片目录、Stage1 根目录、航圈文件。路径必须绝对，文件用 UTF-8，列间为制表符。模板的匿名占位名称只示范结构。
3. 四个塔站用 `tower`，六个屋顶用 `roof`，六个海外站用 `overseas`。不同版本使用相同名称。一个场景在多个候选快照下出现时，先确认选用哪一份。

<a id="flights"></a>
## 航圈与 GPS

优先用真实飞行记录。每个场景提供一个 CSV，训练图按文件名排序后从 0 开始计数，删除索引为 8 的倍数的留出图。CSV 要恰好覆盖余下的训练图。测试原片的 GPS 不参与选图和估框。

| 列 | 约定 |
|---|---|
| `image` | 去畸变图完整文件名，含扩展名，区分大小写 |
| `raw` | 相对原片根目录的路径。与 image 同名可留空 |
| `group` | 从 0 连续编号的真实航圈。v1、v2、v3 支持 2 到 8 组 |
| `order` | 圈内拍摄顺序或沿轨迹顺序的整数，同圈不能重复 |
| `probe` | 0 或 1。全部留空时在每圈等距选择 6 张训练图。只排除额外干预，仍参与常规训练 |

v4 和 v5 保留原有分组约束，需要恰好 4 组，每组 6 张训练探针和至少 8 张其他训练图。可以在全部场景开工前把 `flights` 列显式设为 `height4` 来验证跨场景适配。此选项按训练原片 GPS 高程分四个等数量层，层内按方位角排序，要求原片与去畸变图同名。它是代理分组，无法证明为四个物理航圈。飞行轨迹不同、平层屋顶或高程噪声可能显著改变准入和分裂行为。分组方案应预先确认、冻结、在各版本间共享并在报告中列出。禁止看到成绩后改分组。

先核对 `manifest/<scene>/test_index.json`、`manifest.json` 中的分组数量、GPS 残差与比例尺。缺 EXIF、高程退化、航圈不明、中心点不足或无有效 ROI 时记下原因。不得训练时借用测试标注，或把无有效区域的分数记成零。

## P1 到 P2 · 同一套命令逐个执行

把下列路径换为本机实际路径。先从项目目录执行，只运行已分配给你的单卡任务。多卡时每个进程独占一张卡并显式指定独立目录。

```bash
export P=/absolute/path/to/python
export W=/absolute/writable/path/to/benchmark
export RUN="$W/primary"
export OFF=/absolute/path/to/frozen-inria
export ROI=/absolute/path/to/project-containing-roi_metrics
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 PYTHONDONTWRITEBYTECODE=1
df -h "$W"
nvidia-smi
"$P" -B suite.py freeze --root "$RUN" --scenarios "$W/scenarios.tsv"
```

冻结只执行一次。每景 `stage1_md5.tsv` 记录两个输入子目录的文件 MD5、字节数和相对路径，运行卡的 `stage1_md5` 为该场景清单文件的 MD5。总清单加一列场景名。保留 `protocol.json`、`test_index.json` 和训练相机清单。遇到阻塞，检查 `manifest/status.json`，在新目录修正，不覆盖已有快照或清单。

先核对官方 `train.py --help`、`render.py --help`、`metrics.py --help` 和 `python -m roi_metrics --help`。官方训练器若没有 `--llffhold` 参数，必须确认内部分割为 8，渲染后还会逐张核对留出 GT 像素。官方没有 `--seed` 时只接受源码可核实的 0，其余种子需先由评测团队统一提供支持。ROI 接口只看到进程内逻辑 GPU 0，需要核实它不会重设外部设备选择。

```bash
export S=tower1
export META="$RUN/manifest/$S"
export REF="$RUN/baseline/$S"
export PHOTO=/absolute/path/to/the-agreed-photos-for-this-scene
COMMON=(--manifest "$META" --official "$OFF" --roi-project "$ROI" --roi-photos "$PHOTO" --seed 0)
"$P" -B run_one.py "${COMMON[@]}" --method official --out "$REF"
```

官方分支在本次运行目录创建 `stage1_view`，复制三份二进制稀疏文件并引用只读图像目录，避免默认 PLY 写回 Stage1。LeGS 直接读二进制点列并在模型目录生成 `input.ply`。训练、渲染、全图评分、ROI 评分各有日志。检查两套渲染一致的 GT 顺序与尺寸。若外部 ROI 评估器重新拟合每个模型的框，应先改用团队统一的冻结评价区域并核对像素覆盖，再做横向比较。

### 外部指标字段

在第一份官方输出上检查 JSON 的真实字段。将 [fields.example.json](examples/fields.example.json) 复制到 `$W/fields.json` 并按实际结构修改。每项指向模型目录内的相对文件和 JSON Pointer，例为 `results.json#/ours_30000/PSNR`。模板的 ROI 和掩码字段只是示例。若语义评估独立运行，使用团队指定的 U-Net 与预处理生成每个模型的结果，并将文件路径写进映射。不要猜测字段、复用别的模型的掩码分数或编造缺失值。收集程序要求七个不同字段和有效的效率记录。

```bash
"$P" -B finish.py --root "$RUN" --scenario "$S" --method official --fields "$W/fields.json"
```

先在 tower1、tower3 跑通官方 30k 和完整评价，确认量级正确，再完成其余官方基线。切换场景时重设 `S`、`META`、`REF`、`PHOTO` 和 `COMMON`。确认相同场景、种子和清单的基线为 `ok` 后再执行各版本。

```bash
export METHOD=v1
export OUT="$RUN/modeA/$METHOD/$S"
"$P" -B run_one.py "${COMMON[@]}" --method "$METHOD" --baseline "$REF" --out "$OUT"
"$P" -B finish.py --root "$RUN" --scenario "$S" --method "$METHOD" --fields "$W/fields.json"
```

按 v1、v4、v2、v3、v5 顺序，各版本先本地十景，再海外六景。不得让第一次官方检查通过前的试跑进入主表。运行器不会自动重试或删除模型。磁盘紧张时在审核和归档已完成的产物后再继续。

## P4 · 汇总及复核

```bash
"$P" -B suite.py report --root "$RUN"
```

- `index.html` 直接双击查看，`index.json` 可在页面中导入。两者包含相同的冻结结果和已经归档的裁剪图。
- `results/results.csv` 使用固定 29 列，保留 96 行，包括尚未运行、输入阻塞、执行失败、待补指标和校验失败。Stage1 专属指标在模式 A 留空。
- `results/report_draft.md` 提供分组均值、中位数、逐场景配对差值、组内平均和中位差、胜场和异常清单。每景权重相同。LPIPS 越低越好。dilution 为 ROI-PSNR 减全图 PSNR，不宜脱离全图和 ROI 的绝对值解释。
- `run_card.json` 记录实际 argv、工作目录、版本或源码哈希、GPU、超参、时间、显存、点数、输出位置和证据。显存采用 nvidia-smi 每 250 毫秒采样的训练进程峰值，可能漏掉瞬态峰值。跨方法渲染耗时是渲染脚本墙钟时间除以帧数，包含加载与 PNG 写入。LeGS 另记逐帧同步渲染时间与 Torch 峰值，两个口径不能混用。
- 第一轮汇总后仍需补入两个场景的三种子方差、实际复跑次数、环境版本、评价器/权重版本和 2 到 4 个固定区域的成对图，再写正式报告。对屋顶和无设备场景分别说明 ROI 定义、掩码有效像素和失败情况。
- 视觉取样事先固定视角和窗口，保留 GT、官方、五个版本。重点看细线连续性、设备边缘重影、支架断裂、遮挡和模糊，不凭最优个例选方法。对主 ROI 均值、配对中位数和去单视角敏感性分别核对。
