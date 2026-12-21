# 现场资料接入与场景约定

下列命令在仓库根目录执行，`python` 指安装了本项目的 Python 3.11 解释器。`private/` 为本地示意路径，原始素材和复核记录均由使用者提供。

## 1. 盘点输入

```powershell
python -m agentic3d survey --photos private/photos --mesh private/site.ply --out outputs/survey
```

也可以只传 `--photos` 或 `--mesh`。照片按相对路径排序并分配帧号，`photos.csv` 记录 EXIF GPS IFD、XMP、方向和有效性。有完整经纬高时按帧号输出 `camera_enu.csv`，优先使用完整的航拍 XMP，其次是 EXIF。相机坐标以样本中心为原点，单位为米。核对相机高度基准后再使用，缺高程的照片不会填入零高度。

网格支持顶点在先、面在后且列表等长的二进制小端三角 PLY，或包含 `vertices[N,3]` 和整数 `faces[M,3]` 的 NPZ。面索引从 0 开始。程序分别按 7° 和 14° 的相邻面法向阈值归并平面，输出 `faces.json`、`coarse_faces.json`、`housing_candidates.json`、`upright_candidates.json` 和三个正交投影。`--limit` 控制精拟合的候选数量，不限制最终设备数。

## 2. 绑定照片、尺度与北向

已有标定相机时，在同一张照片中选取至少十组分布良好的三维点与像素坐标。`pose` 的输入是含以下字段的 JSON 对象。

| 字段 | 约定 |
| --- | --- |
| `points`、`pixels` | 一一对应的网格 XYZ 与原图像素 XY，原点在图像左上角 |
| `K`、`image_size` | 3×3 相机内参矩阵和 `[宽, 高]` |
| `distortion` | 可选的 OpenCV 畸变系数 |

```powershell
python -m agentic3d pose private/ties.json
python -m agentic3d align examples/controls.json
```

第一条命令需要 `vision` 依赖。核查内点覆盖、相机中心和像素残差。纹理图集可借助 `agentic3d.registration.correspondences` 获取候选同名点，要求纹理与 UV 一致且区域无歧义。旋转原图时需同步更新内参和像素坐标。

第二条命令可直接运行。`align` 读取成对的 `[网格坐标, 东北天坐标]`，至少三组，水平分布不能共线。合成示例预期每单位 0.5 米、绕 Z 轴逆时针 90°、平移 `[10,20,5]` 米。现场使用同一帧的网格相机中心与 ENU 记录配对，或使用测量控制点。仅有文件顺序无法确认对应关系。输入坐标系须已调平且 Z 向上。

`survey.json` 初始尺度和北向均为空。缺控制点时可采用有记录的实测距离或估算尺度。标明依据，在证据不足时保留假设标记，北向未知时使用 `rotation: null`。

## 3. 逐件复核场景

使用 `python -m agentic3d demo --out outputs/template` 得到可运行的 `scene.json`。可参考 [示例生成器](../agentic3d/demo.py) 在自己的脚本中按同一结构创建场景，或对照字段编辑 JSON。`survey` 只输出证据和候选，需另行完成对象确认、分组与建模。

| 字段 | 含义 |
| --- | --- |
| `project_id`、`title`、`datum` | 建议固定项目 ID，提供标题和高度零点说明。IFC 标识使用项目 ID，缺省时用标题 |
| `units`、`origin`、`metres_per_unit` | `m`、原始网格中的局部原点、每网格单位对应的米数。模型点等于 `(原始点 − origin) × metres_per_unit` |
| `rotation` | 从网格水平轴转到 ENU 的逆时针角度，单位为度。模型保留本地轴，不要再次旋转几何 |
| `palette`、`groups`、`roots` | 材质键映射到 `[六位RGB, 粗糙度, 金属度, 名称]`，组键映射到名称，支撑根默认 `["Site"]` |
| `objects[]` | 每件包含唯一 `id`、`kind`、`group`、`center`、`support`、`evidence`、布尔值 `assumed` 与非空 `solids` |
| 设备字段 | `role` 取 `antenna` 或 `radio`，`size` 表示宽、深、长，`R` 的列为局部轴，可用 `attachment` 记录连接件 |
| 线缆字段 | `near_end` 与 `other_end` 取对象 ID 或 `unresolved`，仅统计可见扫掠路径长度 |

所有实体坐标均为本地场景中的米制坐标。`m` 指材质键。直线拉伸用 `c` 表示几何中心，`B` 为右手正交矩阵，沿第三列方向拉伸 `h`。`rect` 还需宽 `w`、深 `t`。`round` 和 `pipe` 使用半径 `r` 和分段数 `k`，管材另需壁厚 `g`。`L`、`C`、`gusset`、`rounded`、`polygon` 使用简单二维轮廓 `poly`。`sweep` 使用有序路径 `xyz`、半径 `r` 和分段数 `k`。

天线局部 +Y 指向面板外侧，法线向下对应正机械下倾。盘形设备使用 `shape: "disk"`，`size` 为两项直径和轴向厚度。设备外壳与支架分开，避免夹具影响尺寸。检查上下夹具是否随倾角调整，RRU 候选的侧挂位置应有多视图依据。平面法线无法推断电下倾。

## 4. 构建与回读

```powershell
python -m agentic3d audit private/scene.json
python -m agentic3d build private/scene.json --out outputs/final --mesh-check private/site.ply --ifc --render
```

支持读取 `.json.gz`。`--mesh-check` 应使用与场景同一原点、同一坐标轴的原始网格。`angle_checks.json` 保存多个前表面窗口的拟合结果，某窗口缺少足够样本时会跳过。先核对设备位置、支承、倾角和异常接触，再按 [验证记录](validation.md) 核查模型与台账。

`inventory.csv` 记录全部构件及世界坐标包围盒跨度，`equipment.csv` 记录设备局部尺寸与挂高，`cables.csv` 记录可见线缆。`index.html` 可离线使用，需浏览器支持 WebGL 2 和 DecompressionStream。页面内嵌几何和证据，分享前请与模型文件一同检查敏感信息。
