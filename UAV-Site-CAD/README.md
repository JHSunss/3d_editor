# UAV Site CAD

输入同一无线站点的一组无人机环拍照片，输出三张可编辑的 CAD 复核图。提供桌面界面和命令行，照片处理、候选复核与 CAD 转换均在本机执行。

| 图号 | 图纸 | 包含内容 |
|---|---|---|
| SC-01 | 无线站点总平面图 | 围界、室外设施、塔脚中心距、坐标和参考北向 |
| SC-02 | 无线铁塔设备平面图 | 分层俯视、面板朝向、抱杆、扇区和箱体候选 |
| SC-03 | 无线铁塔侧视图 | 同一座塔的两个立面、分扇区侧视、设备参数表 |

**请先按资产复核图使用。** 照片推断结果保留候选标记。电下倾、厂家、频段、线缆配对与机房内部需要其他依据。尺度与方向未经独立校准时，不能用于施工或验收。

## 第一次运行

推荐 Windows 64 位和 Python 3.11。进入本分支下的 `UAV-Site-CAD` 目录，双击 [Start-SiteCAD.cmd](Start-SiteCAD.cmd)。首次启动会在本目录创建虚拟环境并联网安装依赖。在界面里选「合成示例」，选择交付目录，点击「开始处理」。示例使用虚构的四腿塔，不需要现场数据。

也可在当前目录用 PowerShell 安装。

```powershell
py -3.11 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -e .
& $py -m sitecad demo --out outputs/demo --dwg off
& $py -m sitecad gui
```

其他平台可调用虚拟环境中的 `python -m sitecad`。桌面端依赖 Tk，命令行不需要 Tk。程序使用 CPU，建议预留几 GB 工作空间。参数 `--threads` 控制照片匹配与重建的并发数。

### DWG 交付

DXF 2010 与 PDF 可直接生成。生成 DWG 2010 另需本地安装 [ODA File Converter](https://www.opendesign.com/guestfiles/oda_file_converter)。在桌面界面中选择可执行文件，或指定 `--oda` 路径。也支持环境变量 `ODA_FILE_CONVERTER`。仓库不含转换器或商业字体。

- `--dwg required` 要求三张 DWG 均转换成功并通过回读。
- `--dwg auto` 默认自动查找转换器。没有安装时交付 DXF、PDF 与清单，明确报告缺少 DWG。
- `--dwg off` 跳过转换。已找到转换器但转换失败时保留重建缓存，避免输出半套文件。

Windows 默认使用微软雅黑生成中文 PDF。其他系统可将 `SITECAD_FONT` 指向支持中文的 TrueType 字体。没有可嵌入字体时使用中文 CID 字体，阅读器可能需要本地字体支持。编辑 CAD 时若有缺字，请将 CN、CNB 样式映射到本机中文字体。

## 从照片出图

每站单独一个照片文件夹，支持 JPEG、PNG、TIFF。保留相机元数据，尽量按拍摄顺序命名。请把输出与缓存放到照片目录之外，为每个版本选择新目录。以下命令沿用上面的 PowerShell 变量。

```powershell
& $py -m sitecad run private/photos --station ST-001 --out outputs/ST-001-R01 --dwg required
```

也可分两步操作，便于先检查配准与地理定标。

```powershell
& $py -m sitecad survey private/photos --station ST-001 --work private/job
& $py -m sitecad build private/job --out outputs/draft --dwg auto
```

程序用 [PyCOLMAP](https://colmap.github.io/pycolmap/pycolmap.html) 恢复相机和稀疏点，利用带高程的相机定位记录估计尺度与北向，再进行局部立体匹配。面板、箱体、圆盘和支承来自多视角几何和外观筛选。证据不足时保留未知项或停止定标。

### 补点与重绘

打开工作目录中的 `review.html`，按编号切换证据照片。紫色的低置信度候选默认不进入 CAD。可排除误检、选入候选，或在不同照片中点选同一个物理特征后导出 `marks.json`。没有可靠尺度时，在这里填写至少三个非共线、坐标已知的控制点，再重绘。

```powershell
& $py -m sitecad build private/job --marks private/marks.json --out outputs/reviewed --dwg required
& $py -m sitecad draw outputs/reviewed/site.json --out outputs/replot --dwg auto
```

一键 `run` 默认在输出目录旁建立同名的 `_work` 缓存。复核重绘无需再次匹配照片。设备字段和已复核三维模型入口见 [操作与几何说明](docs/workflow.md)。

## 交付目录

| 文件 | 用途 |
|---|---|
| `DWG/` | 可选的三张 DWG 主图，经转换回读 |
| `DXF/` | 同号的三张交换图，模型空间采用 1:1 毫米，布局为 A2 横向 |
| `SiteCAD.pdf` | 从保存后的 DXF 绘制的三页矢量审阅版 |
| `equipment.csv` | 塔上设备编号、坐标、参考高度、角度、候选状态与证据照片编号 |
| `site.json` | 可编辑的站点几何与来源状态，作为重绘输入 |
| `checks.json` | 定标方法、回读状态、投影数量、需复核的角度与标签 |
| `SiteCAD.zip` | 以上文件的压缩包，不包括照片、缓存、程序或转换器 |

**隐私**　原片、照片索引、相对相机位置与重建缓存仅用于本地工作。交付包仍含站点名称、相对几何和设备数据，分享前需核定授权范围。实际数据请放在仓库外，或使用已忽略的 `private/` 与 `outputs/`。

## 开发和验证

```powershell
& $py -m pip install -e ".[test]"
& $py -m pytest -q
& $py -m ruff check .
```

了解 [测试范围和实际局限](docs/validation.md)。完整参数见 `python -m sitecad run --help`。
