# TowerCenter R6

R6 使用两张静止正俯图和一次围框选择，估计塔轴相对第一机位的水平位置。输入包括相机内参和两次曝光之间的相对高差。算法从图像估计水平漂移，无需塔高、构件实际尺寸、站点身份或绝对坐标。

冻结批次为 **r6a**。主测高差为 2 米，对照为 5 米。离线实验把已确认且水平误差不超过 0.50 米记为成功。该门限用于事后评分，算法运行时没有真实塔心。图像匹配分数也不代表成功概率。

## 校验与测试

在 `TowerCenter_R6` 目录中使用 Python 3.11。第一条命令只需要标准库。后两条命令安装推断依赖并运行独立的合成图测试。

```sh
python check_freeze.py
python -m pip install numpy==1.24.3 opencv-python-headless==4.10.0.84
python -m unittest discover -s tests -p "test_*.py" -v
```

[冻结清单](FREEZE.json) 固定了 42 个来自原实验包的文件。校验程序也核对[评估前锁定的算法摘要](design/lock_r6a.json)。请保留原始文件的换行格式。公开测试在内存中生成带背景、前景和已知位移的双深度图像，覆盖三边形与四边形、横移和亮度变化、重复帧及空白图像。

## 调用定位算法

入口是 [src/final6.py](src/final6.py) 中的 `locate`。在本目录运行时将 `src` 加到 Python 的模块搜索路径。下面的变量由调用方提供。

```python
import sys
sys.path.insert(0, "src")
from final6 import locate

def estimate(first, second, polygon, principal, focal_px, rise_m):
    result = locate(first, second, polygon, principal, focal_px, rise_m)
    if not result["accepted"]:
        return None, result["reason"]
    return (result["ex"], result["ey"]), None
```

- 两帧为同尺寸的 OpenCV BGR 图像，使用相同内参、正俯方向与航向。应先完成去畸变和姿态对齐。
- `principal` 为主点像素坐标，`focal_px` 为等效像素焦距，`rise_m` 为第二机位相对第一机位的正向升高量，单位为米。
- `polygon` 含首帧框心 `u, v`、边数 `n`、像素边长 `side` 和弧度角 `theta`。顶点定义在 [profiles6.py](src/profiles6.py) 中，示例见 [tests/test_r6.py](tests/test_r6.py)。
- 仅在 `accepted` 为真时使用结果。`ex, ey` 从第一机位的铅垂投影起算，沿画面向右和向下为正，单位为米。`move_x, move_y` 是估计的相机横移。从第二机位起算时，用前者减去后者。
- `hat_h` 是相机到参考围框平面的距离估计。拒判时可能保留试算值供排查，不能当成有效位置。

## 算法与实验代码

1. [motion6.py](src/motion6.py) 和 [exposure6.py](src/exposure6.py) 从共享图像特征估计运动与亮度变化。
2. [profiles6.py](src/profiles6.py) 与 [matcher6.py](src/matcher6.py) 沿围框评估多种尺度，合并亮度、梯度、对比度及角点支持。
3. [gate6.py](src/gate6.py) 与 [final6.py](src/final6.py) 检查竞争峰、结构覆盖和逐边一致性，保留明确的拒判状态。
4. [reference](reference) 保留 R5 对照实现。[jobs6.py](src/jobs6.py) 负责输入调度，[score6.py](src/score6.py) 与 [analyze6.py](src/analyze6.py) 用于匹配完成后的实验评分。

此目录为代码交付。原版 `run.py`、`verify.py`、`demo.py` 及报告模板供持有原实验材料的环境使用，依赖相邻的 R3、R3_GS、R4、R5 项目以及本地设计文件、观测数据、结果表和缓存。完整实验的库版本见 [requirements.txt](requirements.txt)。本站点图像、模型、轨迹、报告成品和压缩包均未随代码发布。仅使用公开仓库时，请按上面的校验与测试说明操作。

本版本用于离线定位研究。运动估计依赖足量的静态公共特征和准确的相对高差。未提供飞控接口，仿真检验不构成实飞安全保证。
