# TowerCenter R8-B

用两张静止俯视图和一次人工选框，估计格构塔顶部承重围框中心相对两次曝光机位的水平位置。推断使用传统视觉。输入包括相机内参和实际相对高差，无需塔高、构件尺寸、站点身份、绝对坐标或实测横移。

**[R1 到 R8 演进报告 · 20 页 PDF](output/pdf/从四圈航线到一次选框_R1-R8.pdf)**　·　[离线 HTML 版](output/pdf/从四圈航线到一次选框_R1-R8.html)　·　[路线长图](report/R1-R8演进路线图.png)　·　[冻结清单](FREEZE.json)

报告第 2 页概览八轮演进，第 11 页解释孤立尺度峰，第 12 页是第二批独立机位结果，第 15 页把不同版本放回同一批照片比较。前两轮研究航线与能耗，塔心定位从 R3 开始。

## 冻结范围与复核

批次 `r8b`。定位入口是 [consensus8.prepare](src/consensus8.py) 和 [center8.confirm](src/center8.py)。[A 版锁定记录](design/policy8.json) 和 [B 版锁定记录](design/policy8b.json) 保留算法的评估前摘要。B 版检查两帧独立支持的尺度，保护一致的围框免受孤立异常峰干扰。反向观测和多框复核属于另行评估的可选分支，默认关闭。

在此目录使用 Python 3.11。第一条命令只依赖标准库。其余命令安装依赖并在内存中生成测试图，覆盖三腿与四腿、横向漂移、亮度变化、2 米和 5 米高差、尺度冲突与拒判。

```sh
python check_freeze.py
python -m pip install -r requirements.txt
python -m unittest discover -s tests -p "test_*.py" -v
```

校验器检查 117 个原始文件和 3 份报告材料的字节摘要。克隆时保留仓库的换行设置。独立合成测试不需要历史研究目录。用于测试的人工构造场景不代表现场准确率。

## 处理自己的图像

两帧均需为相同焦距、相同裁切、已经去畸变的 1920 × 1080 BGR 图像，横纵像素焦距相等。默认假设正俯且两帧方向已对齐。`--focal`、`--cx`、`--cy` 是当前分辨率的像素内参，`--rise` 是上方相机相对首帧实际升高的米数。下例的标定值仅用于演示。

```sh
python pair.py --first first.jpg --upper upper.jpg --rise 2 --focal 1340 --cx 960 --cy 540 --out preview.html
```

网页内嵌两张图片，保存在本机。检查主腿钢架，最多选择一项，没有可信候选时选“都不是”。`--mode parallel` 可校正小幅相对旋转，但仍需可信的首帧铅垂方向。`--mode opposite` 针对近 180° 的朝向变化，仅适用于相机固定偏差且转轴近似铅垂的试验条件。它无法保证消除相对地面固定的倾斜。`--multi-review` 开启另行评估的多框复核。

```python
import sys
sys.path.insert(0, "src")
from consensus8 import prepare, confirm

def estimate(first, upper, principal_xy, focal_px, rise_m, choose_once):
    options = prepare(first, upper, principal_xy, focal_px, rise_m)
    choice = choose_once([c["box"] for c in options]) if options else 0
    return confirm(options, choice)
```

按显示顺序从 1 编号，0 表示跳过。内部 `rank` 只是原候选标识。结果为 `None` 或包含 `first`、`upper` 和 `height` 的字典。水平坐标沿对齐后首帧画面向右、向下为正，单位米。`height` 是相机到目标平面的估计距离。程序不连接无人机或飞控，不提供绝对经纬度。

## 如何读结果

第二批 216 个机位各用四种成像，共 864 组。模拟飞手在展示顺序中确认第一项几何合格的候选。按 0.50 米水平容差，R7 成功 854 组，R8-B 成功 853 组。将每个展示项各点一次，含有确认后超差选项的列表从 87 组降到 0 组。平均显示项从 5.00 减到 2.35，已确认误差的 P90 从 2.88 厘米变为 3.62 厘米。

第二批中 A 和 B 版给出的列表相同。已知反例附近、画幅边缘、单管塔和共同倾斜仍有失败案例。列表风险不能当作真人误选率，离线仿真也不能代替实飞验证。

## 公开材料边界

保留推断代码、对照与实验脚本、报告模板、锁定记录和指定的演进报告。报告内的示意和虚拟渲染随报告提供。原始照片、站点模型、逐机位数据、盲测题库和完整实验压缩包留在原工作区。公开版使用上面的校验器、合成测试和自有图对入口。归档中的 `run.py`、`verify.py`、`demo.py`、`compare.py` 与整批复核脚本需要配套研究材料。
