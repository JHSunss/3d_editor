"""参数化生成角钢（L 型）理论表面点云。

坐标系约定（单位与调用方保持一致，默认毫米）：
  x 轴      —— 长度方向（杆的纵向），范围 [0, length]
  y-z 平面  —— 截面平面
  截面 L 形：两条腿分别沿 +y 和 +z 方向伸出，外角在原点 (0,0)
    - 水平腿：y ∈ [0, leg_width], z ∈ [0, leg_thickness]
    - 垂直腿：y ∈ [0, leg_thickness], z ∈ [0, leg_width]

当前为直角简化模型（无内/外圆角）。后续若要标准圆角，只需在截面
边界处追加圆弧采样，函数签名与返回值保持不变。
"""

import numpy as np


def _linspace(a, b, spacing):
    """按给定间距生成闭区间等分点，保证至少 2 个点。"""
    n = max(int(np.floor((b - a) / spacing)), 1) + 1
    return np.linspace(a, b, n)


def generate_angle_pointcloud(leg_width=50.0, leg_thickness=5.0,
                              length=5000.0, spacing=1.0):
    """生成角钢理论表面点云。

    参数
    ----
    leg_width, leg_thickness : 腿宽 / 腿厚（单位与调用方一致）
    length : 长度
    spacing : 表面采样间距（越小点越密，配准与距离计算越精确，但更慢）

    返回
    ----
    points, normals : 均为 (N, 3) float64 数组
        normals 为各面指向外（远离材料）的单位法向，供点到平面 ICP 使用。
    """
    b = float(leg_width)
    t = float(leg_thickness)
    L = float(length)

    pts = []
    nrm = []

    def add_face(uu, vv, xyz_fn, normal):
        u, v = np.meshgrid(uu, vv, indexing='ij')
        X, Y, Z = xyz_fn(u, v)
        p = np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=1)
        n = np.tile(np.asarray(normal, dtype=float), (p.shape[0], 1))
        pts.append(p)
        nrm.append(n)

    xs = _linspace(0.0, L, spacing)

    # 1) 底面（水平腿外侧面，z = 0）
    add_face(xs, _linspace(0.0, b, spacing),
             lambda u, v: (u, v, np.zeros_like(u)), (0, 0, -1))
    # 2) 左面（垂直腿外侧面，y = 0）
    add_face(xs, _linspace(0.0, b, spacing),
             lambda u, v: (u, np.zeros_like(u), v), (0, -1, 0))
    # 3) 垂直腿端面（z = b）
    add_face(xs, _linspace(0.0, t, spacing),
             lambda u, v: (u, v, np.full_like(u, b)), (0, 0, 1))
    # 4) 垂直腿内侧面（y = t, z ∈ [t, b]）
    add_face(xs, _linspace(t, b, spacing),
             lambda u, v: (u, np.full_like(u, t), v), (0, 1, 0))
    # 5) 水平腿内侧面（z = t, y ∈ [t, b]）
    add_face(xs, _linspace(t, b, spacing),
             lambda u, v: (u, v, np.full_like(u, t)), (0, 0, 1))
    # 6) 水平腿端面（y = b）
    add_face(xs, _linspace(0.0, t, spacing),
             lambda u, v: (u, np.full_like(u, b), v), (0, 1, 0))

    # 两端端面（x = 0 与 x = L），截面由两个矩形构成
    for x0, n0 in [(0.0, (-1, 0, 0)), (L, (1, 0, 0))]:
        # 矩形 A: y ∈ [0, b], z ∈ [0, t]
        add_face(_linspace(0.0, b, spacing), _linspace(0.0, t, spacing),
                 lambda u, v, x0=x0: (np.full_like(u, x0), u, v), n0)
        # 矩形 B: y ∈ [0, t], z ∈ [0, b]
        add_face(_linspace(0.0, t, spacing), _linspace(0.0, b, spacing),
                 lambda u, v, x0=x0: (np.full_like(u, x0), u, v), n0)

    return np.concatenate(pts, axis=0), np.concatenate(nrm, axis=0)
