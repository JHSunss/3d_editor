# LeGS ROI · v1 到 v5

这五个版本共享 [LeGS 可学习密度控制](https://github.com/AaronNZH/LeGS/tree/c2c62100a9af593c8507fa735917c3e4ecb3cc85) 和同一套训练入口。它们接收去畸变图、COLMAP 位姿、稀疏点及训练照片的 GPS，只改 **Stage2**。每个版本从同一场景的稀疏点独立起跑，不加载其他版本的模型，也不需要预训练控制器或单目深度。

**测试顺序建议为 v1 → v4 → v2 → v3 → v5。** 这个顺序用于优先检验设备细节、结构完整性和局部观感。它来自单场景先导试验，不能作为跨场景排名。正式评测用冻结的官方 Inria 3DGS 作分母。原版 LeGS 和 v1 是方法研究时的参考。

| 开关 | 相对 v1 的变化 | 主要代码 |
|---|---|---|
| `--method v1` | 在 LeGS 上加入三维软框和跨组支持判据，调整增密准入与低透明度点的保护 | [orbit_roi.py](orbit_roi.py) · [gaussian_model.py](scene/gaussian_model.py) |
| `--method v4` | 提交分裂前，用 24 个训练视角评估候选，再用另外 8 个训练视角检查整批修改 | [selector.py](methods/v4/selector.py) · [score.cu](methods/v4/score.cu) |
| `--method v2` | 按可见塔区贡献加权策略奖励，每张图的权重均值为 1 | [v2.py](methods/v2.py) |
| `--method v3` | 根据跨组持续出现的结构残差，在塔区内部重新分配奖励 | [v3.py](methods/v3.py) · [difficulty.py](methods/difficulty.py) |
| `--method v5` | 使用已选定的 D 方案，按可见细节、空间覆盖增量、方向互补性选取并排序部分训练图 | [schedule.py](methods/v5/schedule.py) · [camera_plan.py](methods/v5/camera_plan.py) |

v4 和 v5 各自继承 v1。v3 复用 v2 的反馈接口，重新计算权重。五版共用 [训练循环](train.py)、[版本分派](methods/dispatch.py)、[控制器](scene/rl_controller.py)、[奖励状态](utils/rl_utils.py) 和 [修正部分图块边界的光栅器](submodules/diff-gaussian-rasterization_fastgs)。激活任何一个版本都不会同时启用其他试验分支。

## 16 场景离线看板

下载后用浏览器打开 [dashboard/index.html](dashboard/index.html)，初始为空白 16 × 6 矩阵。将 [AGENT_PROMPT.md](AGENT_PROMPT.md) 交给执行机器上的 Agent。场景和评价接口确认后，按 [DASHBOARD.md](DASHBOARD.md) 归档。运行目录的 `index.html` 是生成的结果快照，支持直接打开、本地导入 JSON 或 CSV、按组配对、查看异常、同视角滑动对照和另存 HTML。

```bash
# 成功任务补齐外部指标后执行，失败和待补记录也会刷新
"$P" -B finish.py --root "$RUN" --scenario "$S" --method "$METHOD" --fields "$W/fields.json"
# 任何时候都可以从现有运行卡重新汇总，不会启动训练
"$P" -B suite.py report --root "$RUN"
```

## 从下载包开始

进入本目录执行命令。仓库根目录的程序和依赖属于其他项目。完整基准操作见 [BENCH16.md](BENCH16.md)，上游代码、适配范围与许可见 [NOTICE.md](NOTICE.md)。

### 1. 构建与自检

目标为 Linux、Python 3.10+、支持 CUDA 的 PyTorch 与配套 torchvision、匹配的 CUDA Toolkit 和 C++ 编译器。建议为此工程使用独立环境，保持官方基线环境冻结。三项 PyTorch 扩展与 v4 评分核都从随包源码构建，包含 GLM 头文件。没有对外部子模块目录或旧服务器的运行时依赖。

```bash
export PYTHON=/absolute/path/to/python
export CUDA_HOME=/absolute/path/to/cuda
export PATH="$CUDA_HOME/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1
export CUDA_DEVICE_ORDER=PCI_BUS_ID
export CUDA_VISIBLE_DEVICES=0  # 替换为已分配的空闲物理卡
df -h .
nvidia-smi
"$PYTHON" -B -c 'import torch,torchvision; print(torch.__version__,torch.version.cuda,torch.cuda.get_device_name(0))'
"$PYTHON" -B -m pip install -r requirements.txt
"$PYTHON" -B -m unittest discover -s tests -p 'test_*.py' -q
bash build.sh
"$PYTHON" -B -m tests.gpu_smoke
```

已经满足依赖时可跳过安装。构建输出在本目录的 `.native/`，不会替换环境里原有的官方光栅器。换 GPU 架构、Torch 或 CUDA 版本后用干净副本重新构建。不要用 `python -O` 关闭检查。显存与点数、投影面积和图像尺寸相关，先用代表场景测峰值。

合成测试在临时目录生成 73 张小图和二进制 COLMAP 文件，测试集 10 张。五版各执行至第 3,150 步，检查第一轮 ROI 干预和延迟反馈，再渲染留出图。它不会加入正式结果表。正式运行始终是 30,000 步。

### 2. 单场景冻结

`$STAGE` 下要有扁平的 `images/` 和 `sparse/0/{cameras,images,points3D}.bin`。只接受 PINHOLE 和名称匹配的 RGB JPEG。正式主协议固定文件名排序后每 8 张留出第一张，按原图宽、高分别除以 2 再取整。固定训练划分与高度信息后，五版使用同一份清单。

```bash
export STAGE=/read-only/snapshot/scene
export PHOTOS=/read-only/originals/scene
export WORK=/absolute/writable/path/scene_run
export FLIGHTS=/absolute/path/to/verified_flights.csv
"$PYTHON" -B freeze.py -s "$STAGE" --photos "$PHOTOS" --out "$WORK/manifest" \
  --scenario sample --group tower --flights "$FLIGHTS"
```

航圈表只列训练图，列名是 `image,raw,group,order,probe`。精确格式和高度分组的限制见 [航圈与 GPS](BENCH16.md#flights)。缺少训练 GPS、位姿退化或覆盖不足时保留失败原因。不要挪用测试图、别的场景的框或历史模型填补。

### 3. 单独训练与渲染

```bash
export METHOD=v1
export MODEL="$WORK/$METHOD"
"$PYTHON" -B train.py -s "$STAGE" -m "$MODEL" --method "$METHOD" \
  --manifest "$WORK/manifest" --seed 0 --eval --llffhold 8 --resolution 2 \
  --iterations 30000 --data_device cpu --densification_interval 100 \
  --optimizer_type default --grad_thresh 0.0001 --grad_abs_thresh 0.0004 --mult 0.5
"$PYTHON" -B render.py -m "$MODEL" --manifest "$WORK/manifest" --iteration 30000 --skip_train
```

每次给一个新模型目录。输出包括 `cfg_args`、`optimizer.json`、`roi_box_3000.json`、`roi_box_7000.json`、`roi_events.jsonl`、`training_statistics.json`、`point_cloud/iteration_30000/point_cloud.ply`、同目录下的 `rl_controller.pth`、`test/ours_30000/{gt,renders}/` 和 `render_statistics.json`。训练只在最终步保存模型。PLY 和控制器不含所有优化器状态，不能用来声称无损断点续训。

### 4. 正式比较

用 [run_one.py](run_one.py) 逐个调用官方基线与五个版本并记录运行卡，再用 [collect.py](collect.py) 和 [suite.py](suite.py) 校验及汇总。评估端依赖目标机器已冻结的官方 `metrics.py`、`roi_metrics`、LPIPS 权重、语义掩码链路和 U-Net 权重。部署前先核实外部接口与字段映射。

本目录不含现场数据、GPS 表、模型、权重或任何已跑完 16 场景的成绩。外部评测器缺字段时结果保持待核对状态。
