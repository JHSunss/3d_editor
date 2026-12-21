---
name: reconstruct-site-bim
description: Reconstruct and review tower-site BIM from photographs, an existing triangle mesh or a reviewed metric scene. Use for survey evidence, antenna tilt, radio placement, mounting geometry, cable inventory and verified Blender or IFC4 delivery.
---

# 塔站建模与复核

从仓库根目录运行 `python -m agentic3d`。先阅读 [场景字段和坐标约定](../../docs/workflow.md)，用 `demo` 理解模型结构。现场素材、单站配置和生成物留在本地。示例仅用于检验工具。

## 按输入选择起点

- 已有复核场景时，从 `audit` 开始。保留既有构件编号和项目 ID，避免在 IFC 中生成全新的对象身份。
- 有照片或网格时，运行 `survey`。核实数据集对应关系、坐标轴、重复帧、EXIF 与 XMP 完整性。保留帧号和候选面编号，用多视图排除误判。
- 需要定标时，用 `pose` 求相机在模型中的位置。按帧号将其与局部 ENU 记录逐一对应，使用 `align` 拟合尺度与北向。复核残差分布及独立参照距离。缺测时列出假设和适用范围，不能确定真北时传入 `null`。

## 创建一份可追溯的场景

1. 先确定高度基准、基础和塔身轴线，再拟合主材、腹杆、抱杆及平台。区分钢管外径与壁厚，按可见轮廓建立角钢、槽钢和节点板。
2. 按多个视角定位设备中心，逐件建立外壳、背架、抱箍和支撑关系。以实际外法线计算机械下倾，检查上下夹具的差异和 RRU 侧挂方向。设备类型缺乏证据时保留候选状态。
3. 记录每个对象的 `evidence` 和 `assumed`。把照片帧号、对应网格面或实测记录写进证据字段。仅凭外形不能确定型号、端口和电下倾。
4. 只沿可见路径建立线缆。端点未知时设置 `unresolved`，避免按空间距离自动连到最近设备。保存一份 `scene.json`，保证设备、支撑件和线缆的标识可关联。

## 验证并交付

- 运行 `audit`。修复缺失支承、循环依赖、错误法线、尺寸不一致和异常几何后再生成文件。
- 执行 `build <scene.json> --out <空目录> --ifc --render`。有原始网格时附加 `--mesh-check <mesh.ply>`。工作目录与最终交付目录分开。
- 对照 [验证记录](../../docs/validation.md) 检查两次回读数量、设备局部尺寸、结构诊断和接触关系。查看全景、背面与下倾侧视，对可疑构件回到原始照片复查。
- 交付一套最终模型、离线查看器、设备及线缆台账、校验结果。说明哪些参数有实测依据，哪些属于估算，哪些仍无法确认。单独报告导出误差和现场测量误差。
