# Agentic 3D Builder

把通信塔站的照片、三角网格和经复核的构件记录，整理成可检查的 Blender 模型、IFC4 模型和设备台账。工具保留每个构件的证据、假设与安装关系，支持在没有原始数据的环境中运行合成示例。

<img src="docs/demo.png" width="380" alt="合成三角格构塔的 Blender 渲染图，展示角钢腹杆、抱杆、倾斜天线和无线设备侧挂支架">

## 先试一次

建议使用 64 位 Python 3.11，在仓库根目录运行以下 PowerShell 命令。基础示例无需 Blender、外部数据或 API 密钥。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m agentic3d demo --out outputs/first
Start-Process .\outputs\first\index.html
```

在浏览器中选中 `PANEL-1`，切到“下倾侧视”，检查 **6° 机械下倾**，再对照 `equipment.csv`。示例包含 52 个构件实例和 157 个几何实体。每次运行请使用新的输出目录，以免覆盖既有结果。

需要 Blender 文件、IFC4 与渲染图时，安装可选依赖并复用同一份场景。

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[bim]"
.\.venv\Scripts\python.exe -m agentic3d build outputs/first/scene.json --out outputs/bim --ifc --render
```

`--ifc` 会同时构建并回读 `model.blend`。单独使用 `--blender` 可跳过 IFC 导出。渲染依赖 Blender 的 Python 模块 `bpy`，安装包较大。Linux 和 macOS 可将上述解释器路径换成 `.venv/bin/python`。

## 从现场资料到交付

| 环节 | 做什么 | 可核对的结果 |
| --- | --- | --- |
| `survey` | 读取 EXIF 和航拍 XMP，分割网格平面，筛选竖杆与外壳候选 | 照片索引、相机相对坐标、投影图、候选面 |
| `pose` / `align` | 用同名点估计相机位姿，再用配对的相机中心或控制点估计尺度与北向 | 内点、重投影误差、配准残差 |
| 人工或代理复核 | 对照多视图，逐件确认天线、无线设备、挂架、杆件截面与可见线缆 | 有来源和假设标记的 `scene.json` |
| `audit` / `build` | 验证支撑链、局部尺寸、朝向与下倾，生成单套交付物 | 模型、离线交互页面、三张 CSV 表、回读报告 |

GPS 记录描述相机位置。只有取得网格与测量坐标的可靠对应关系后，才可据此定标。候选面需要复核，设备分类和遮挡处连接不会自动确认为事实。未校准北向时，真方位和扇区留空。

- [实际数据接入与场景字段](docs/workflow.md) 说明如何处理缺失 GPS、复用示例以及构建自己的模型。
- [测试与验证记录](docs/validation.md) 区分导出一致性和现场精度。
- [代理工作说明](skills/reconstruct-site-bim/SKILL.md) 给出各阶段的检查方法与交付条件。

## 开发与测试

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[vision,bim,test]"
.\.venv\Scripts\python.exe -m pytest -q
```

`vision` 提供 OpenCV 相机配准。缺少可选依赖时，对应集成测试会跳过。公开仓库只包含代码、合成案例和汇总验证结果。原始素材、坐标、项目场景和生成的交付文件请保存在仓库外或已忽略的 `private/`、`outputs/` 目录。
