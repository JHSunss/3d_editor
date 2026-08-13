"""生成模拟角钢点云，用于冒烟测试配准+评估流程。

默认生成“干净”点云：理论角钢表面点云施加一个已知刚体变换（模拟 LAS 与
模型坐标系不一致），无噪声、无缺失。跑 main.py 应得到接近 0 的噪声，以此
验证配准收敛、指标计算正确。

可选加高斯噪声 / 下采样 / 离群点，模拟真实无人机扫描。

示例：
    # 干净点云
    python make_synthetic.py --out synthetic_angle.las
    # 加噪声 + 稀疏化
    python make_synthetic.py --noise-sigma 10 --sample 0.3 --out noisy.las
"""

import argparse

import numpy as np

import model


def rotation_matrix(rx_deg, ry_deg, rz_deg):
    rx, ry, rz = np.radians([rx_deg, ry_deg, rz_deg])
    cx, sx = np.cos(rx), np.sin(rx)
    cy, sy = np.cos(ry), np.sin(ry)
    cz, sz = np.cos(rz), np.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def write_las(points, path, scale=0.001):
    """纯 numpy/struct 写 LAS 1.2 point format 0（不依赖 laspy）。"""
    import struct

    n = len(points)
    offset = points.min(axis=0)
    mn = points.min(axis=0)
    mx = points.max(axis=0)

    # 点记录 (point format 0, 每条 20 字节)
    dtype = np.dtype([
        ('x', '<i4'), ('y', '<i4'), ('z', '<i4'),
        ('intensity', '<u2'), ('flags', 'u1'), ('classification', 'u1'),
        ('scan_angle_rank', 'i1'), ('user_data', 'u1'),
        ('point_source_id', '<u2'),
    ])
    rec = np.zeros(n, dtype=dtype)
    rec['x'] = np.round((points[:, 0] - offset[0]) / scale).astype(np.int32)
    rec['y'] = np.round((points[:, 1] - offset[1]) / scale).astype(np.int32)
    rec['z'] = np.round((points[:, 2] - offset[2]) / scale).astype(np.int32)

    # 公共头 (227 字节)
    h = struct.pack('<4s', b'LASF')              # 0  signature
    h += struct.pack('<H', 0)                     # 4  file source id
    h += struct.pack('<H', 0)                     # 6  global encoding
    h += struct.pack('<L', 0)                     # 8  guid data1
    h += struct.pack('<H', 0)                     # 12 guid data2
    h += struct.pack('<H', 0)                     # 14 guid data3
    h += struct.pack('<8s', b'\x00' * 8)          # 16 guid data4
    h += struct.pack('<B', 1)                     # 24 version major
    h += struct.pack('<B', 2)                     # 25 version minor
    h += b'\x00' * 32                             # 26 system id
    h += b'angle_qa'.ljust(32, b'\x00')           # 58 generating software
    h += struct.pack('<H', 1)                     # 90 creation day of year
    h += struct.pack('<H', 2026)                  # 92 creation year
    h += struct.pack('<H', 227)                   # 94 header size
    h += struct.pack('<L', 227)                   # 96 offset to point data
    h += struct.pack('<L', 0)                     # 100 number of VLRs
    h += struct.pack('<B', 0)                     # 104 point data record format
    h += struct.pack('<H', 20)                    # 105 point data record length
    h += struct.pack('<L', n)                     # 107 legacy number of points
    h += struct.pack('<5L', 0, 0, 0, 0, 0)        # 111 legacy points by return
    h += struct.pack('<3d', scale, scale, scale)  # 131 x/y/z scale
    h += struct.pack('<3d', offset[0], offset[1], offset[2])  # 155 x/y/z offset
    h += struct.pack('<d', mx[0])                 # 179 max x
    h += struct.pack('<d', mn[0])                 # 187 min x
    h += struct.pack('<d', mx[1])                 # 195 max y
    h += struct.pack('<d', mn[1])                 # 203 min y
    h += struct.pack('<d', mx[2])                 # 211 max z
    h += struct.pack('<d', mn[2])                 # 219 min z

    assert len(h) == 227, f'header size {len(h)} != 227'

    with open(path, 'wb') as f:
        f.write(h)
        f.write(rec.tobytes())


def main():
    p = argparse.ArgumentParser(description='生成模拟角钢点云')
    p.add_argument('--leg-width', type=float, default=50.0, help='腿宽(mm)')
    p.add_argument('--leg-thickness', type=float, default=5.0, help='腿厚(mm)')
    p.add_argument('--length', type=float, default=2000.0, help='长度(mm)')
    p.add_argument('--spacing', type=float, default=2.0, help='表面采样间距(mm)')
    p.add_argument('--noise-sigma', type=float, default=0.0, help='高斯噪声标准差(mm)')
    p.add_argument('--sample', type=float, default=1.0,
                   help='保留比例(0~1]，模拟稀疏点云')
    p.add_argument('--outliers', type=float, default=0.0,
                   help='离群点比例(0~1)，随机撒在包围盒外')
    p.add_argument('--out', default='synthetic_angle.las', help='输出路径')
    args = p.parse_args()

    print('>> 生成理论角钢点云 ...')
    pts, _nrm = model.generate_angle_pointcloud(
        leg_width=args.leg_width,
        leg_thickness=args.leg_thickness,
        length=args.length,
        spacing=args.spacing)
    print(f'   理论点数: {len(pts)}')

    # 施加已知刚体变换（旋转 + 平移，单位 mm）
    R = rotation_matrix(30, 15, 45)
    t = np.array([3000.0, -2000.0, 5000.0])
    pts = (R @ pts.T).T + t

    # 加噪声
    if args.noise_sigma > 0:
        rng = np.random.default_rng(1)
        pts += rng.normal(0, args.noise_sigma, size=pts.shape)

    # 稀疏化
    if args.sample < 1.0:
        rng = np.random.default_rng(2)
        idx = rng.random(len(pts)) < args.sample
        pts = pts[idx]

    # 离群点（撒在包围盒外围）
    if args.outliers > 0:
        rng = np.random.default_rng(3)
        n_out = int(args.outliers * len(pts))
        lo, hi = pts.min(axis=0), pts.max(axis=0)
        span = (hi - lo) * 0.5
        center = (hi + lo) / 2
        extra = rng.uniform(center - span * 2, center + span * 2, size=(n_out, 3))
        pts = np.vstack([pts, extra])

    # 转米制坐标写 LAS
    pts_m = pts / 1000.0
    write_las(pts_m, args.out)
    print(f'>> 已写入: {args.out}  (共 {len(pts_m)} 点, 单位: 米)')


if __name__ == '__main__':
    main()
