# TowerOrbit R8 · 通信塔静止环飞研究

从塔顶完成标心开始，怎样少停几次，同时覆盖塔顶、塔身和塔下？这里保留 R8 的规划、仿真与评分代码，两次实验的冻结规则，以及 R1 至 R8 的演进简报。

**先读 [两页 PDF](evolution/output/pdf/TowerOrbit_R1-R8.pdf)**，也可以下载 [独立交互版 HTML](evolution/TowerOrbit_R1-R8.html) 在浏览器打开。点选每轮可看实验依据，调节标心读数可以比较三圈与四圈。HTML 无需联网。

## 核心结论

通用候选 **C8U** 只读标心时飞机相对起飞点的高度 T。每圈等角停稳拍摄，保持朝向塔心。底圈相对起飞点 7.5 米，俯角 20°。已知参数版 C8K 还接收钢顶高度与粗挂高，仅在高段使用这两个额外输入。

| 标心读数 | 圈数 | 每圈停点 | 合计停点 | 照片 |
|---|---:|---|---:|---:|
| T < 44 m | 4 | 16、18、22、26 | 82 | 104 |
| T ≥ 44 m | 3 | 18、28、28 | 74 | 102 |

[首次冻结](rules/freeze8.json) 的预算分段方案是 B8U。首测暴露了上部支架的覆盖风险，随后用完整四圈 F8U 替换低标心段，形成 [补充冻结方案](rules/follow8.json) C8U。首测 100 座和追加 80 座分开统计。

- 在追加的 80 个合成布局、每个布局 3 组扰动中，C8U 严格通过 **215/240**，其中塔下通过 227/240。相较 MixU 新增 20 个全站通过工况，另有 1 个原本通过的工况退步。
- 原四圈 A* 的采集段成本为 100%。C8U 两种运动模型的组均耗电为 **79.45% 至 84.66%**。区间反映建模假设，100 个低标心工况的线性模型耗电仍超过 85%。
- 理想点匹配且鳍片可匹配时，设备三边最大误差不超过 20 mm 的比例为 C8U 84.85%、MixU 87.84%、F8U 90.18%。需要严格控制设备尺寸时，仍应比较固定四圈。
- 仅从标心完成计至最后一张，未计起飞、标心和返程。所有结论属于离线模型，尚未用真实电池遥测或 3DGS 成图质量校准。44 m 是研究中测试的切换值。工程没有地理航点或飞控下发接口。

## 在本目录复核

使用 Python 3.11。第一条命令只依赖标准库，第二条只需要 Node.js。发布检查使用 Node.js 24，数值环境见 [requirements.txt](requirements.txt)。

```sh
python -I -S -B check_freeze.py
node tests/public8.js
```

两项检查分别核对文件摘要、原实验锁定关系，以及网页版 46 个高度样例与 JavaScript 规划器的圈数、机位、俯角、航程和两种成本。

安装数值依赖后，可以直接推演或从头生成合成塔进行射线复核。

```sh
python -m pip install -r requirements.txt
python -B tools/guide8.py --mark 43.9 --plan C8U
python -B tools/guide8.py --mark 44 --plan C8U
python -B tools/guide8.py --mark 50 --plan C8K --steel 45 --hang 34
python -B public_replay.py --bridge
python -B public_replay.py --full --workers 4
```

[公开复算入口](public_replay.py) 在临时目录运行原生成器，核对合成输入摘要和 40 对支架变体。旧布局仅提供 [种子列表](tests/previous_seeds.json) 用于查重。默认选择确认组的机柜反例 N8-A4-02，复算 12 条规则 × 3 组扰动。加上 `--bridge` 同时核对确认组的 Python 与 Node 相机序列。`--full` 对 80 座塔的全部 2,880 组方案与工况组合做几何、全塔及塔下判定，与 [留存的结果摘要](tests/synthetic_checks.json) 对齐。完整复核需要更多 CPU 时间和临时空间。数值脚本请保持断言开启。

## 冻结范围与入口

| 路径 | 内容 |
|---|---|
| [FREEZE.json](FREEZE.json) | 原发布包与清单摘要、两次锁定时间、源码和演进报告逐文件校验值 |
| [registration8.json](rules/registration8.json) · [selection8.json](rules/selection8.json) | 允许的输入、评估范围、候选选择与限制 |
| [lock8.py](src/lock8.py) · [follow8.py](src/follow8.py) | 两次实验的选择、锁定与评估入口 |
| [paths7.py](src/paths7.py) · [orbit7.js](src/orbit7.js) | R8 继续使用的规则展开与等角机位生成 |
| [trajectory.py](src/trajectory.py) · [economics7.py](src/economics7.py) | 起停、移动、转场和云台动作的相对消耗 |
| [frames8.js](src/frames8.js) · [study7.py](src/study7.py) · [dimensions.py](src/dimensions.py) | 挂装几何、全网格遮挡、七区交会及独立尺寸拟合 |
| [app](app/) · [tools](tools/) · [tests](tests/) | 仿真工作台源码、实验脚本和原始测试入口 |

保留原 [HTML](evolution/index.html)、[PDF](evolution/output/pdf/TowerOrbit_R1-R8.pdf) 和 [简报源码](evolution/src/) 的原始字节。原版内的扩展链接依赖相邻的历轮工作目录。[独立版](evolution/TowerOrbit_R1-R8.html) 由 [standalone.py](evolution/standalone.py) 移除未附档案的本地链接，保留八轮说明、对比表和高度试算。

本次公开范围为源码、选定的规则与协议、合成试验复核工具和演进简报。原片、真实站点网格、实站衍生位姿表、完整工作台数据、逐例结果、缓存及本地压缩包均未随仓库发布。旧版归档复算、原工作台打包和重新生成原始简报需要本地研究档案。仅使用本仓库时请按上方命令复核。
