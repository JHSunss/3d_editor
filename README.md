# 角钢点云质量评估工具

将无人机激光雷达扫描的角钢点云（LAS），自动配准到参数化角钢理论模型，
并输出 **噪声 / 点密度 / 离群点** 三项质量评估。

## 安装

```bash
pip install -r requirements.txt
```

若 LAS 为 `.laz` 压缩格式，需额外安装 `lazrs` 或 `laszip`。

## 使用

```bash
python main.py --las path/to/angle.las
```

默认假定：角钢 L50x50x5（腿宽 50mm、腿厚 5mm），LAS 坐标单位为米。

常用参数：

| 参数 | 含义 | 默认 |
|---|---|---|
| `--leg-width` | 腿宽 (mm) | 50 |
| `--leg-thickness` | 腿厚 (mm) | 5 |
| `--scale` | 每 1 个 las 单位对应的毫米数 | 1000 |
| `--max-corr` | ICP 最大对应距离 (las 单位)，噪声大时调大 | 0.05 |
| `--export` | 导出带噪声着色的 ply，可回 CloudCompare 查看 | 关 |

## 输出

- `output/noise_density_hist.png` — 噪声、密度直方图
- `output/report.json` — 各项指标
- `output/aligned_colored.ply` — 配准后点云（蓝=贴面，红=偏离），仅 `--export` 时生成

## 方法

1. `model.py` 参数化生成直角 L 形角钢理论表面点云（含外法向）。
2. `register.py` 粗配准（PCA 对齐主轴 + 绕轴角度搜索）→ Open3D 点到平面 ICP 精配准。
3. `evaluate.py` 计算点到理论表面距离（噪声）、局部密度、SOR 离群点比例。

## 已知限制

- 无人机 LiDAR 为厘米级精度，角钢翼厚为毫米级：**厚度方向噪声可能大于厚度本身**，
  属传感器物理极限，评估时重点看长度与翼宽方向。
- 当前模型为直角简化（无圆角），棱线附近噪声估计会略偏大。
- `compute_dimensions()` 已预留尺寸对比接口，尚未实现。
