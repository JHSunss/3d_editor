"""配准后的质量评估：噪声、点密度、离群点。

所有函数默认在“las 坐标单位”下工作；毫米与米之间的换算由 main.py 统一
处理，通过 scale 参数传递。
"""

import numpy as np
from scipy.spatial import cKDTree


def nearest_surface_distance(measured, model_pts):
    """实测点到理论表面的最近距离（即到模型点云的最近邻距离）。

    返回 (N,) 数组。该距离即为“噪声”的度量：理论表面到实测点的偏移。
    """
    tree = cKDTree(model_pts)
    dist, _ = tree.query(measured)
    return dist


def compute_density(points, radius, tree=None):
    """局部点密度：每点半径 radius 邻域内点数 / 圆面积(π r^2)。

    返回单位面积点数数组（对平面型表面近似有效）。
    """
    if tree is None:
        tree = cKDTree(points)
    counts = np.array([len(idx) for idx in tree.query_ball_point(points, radius)])
    return counts / (np.pi * radius ** 2)


def sor_outliers(points, k=20, std_ratio=2.0, tree=None):
    """SOR 统计离群点剔除。

    对每点计算 k 近邻平均距离，超出 (mean + std_ratio * std) 视为离群点。
    返回 (inlier_mask, mean_knn_dist)。
    """
    if tree is None:
        tree = cKDTree(points)
    dist, _ = tree.query(points, k=k + 1)
    mean_d = dist[:, 1:].mean(axis=1)
    thr = mean_d.mean() + std_ratio * mean_d.std()
    inlier = mean_d <= thr
    return inlier, mean_d


def compute_dimensions(aligned_measured, leg_width=None, leg_thickness=None,
                       scale=1.0):
    """【预留接口】后续在此实现长度 / 翼宽 / 翼厚测量并与真值对比。

    形参已预留（aligned_measured 为配准到模型坐标系的实测点，
    leg_width / leg_thickness 为真实尺寸真值），直接填充实现即可。
    当前返回 None。
    """
    return None


def make_report(measured, model_pts, scale=1.0, fitness=None, icp_rmse=None,
                radius_mm=10.0, sor_k=20, sor_ratio=2.0):
    """计算全部评估指标，返回 (report_dict, dist, density, mean_d, inlier)。

    scale : 每 1 个 las 单位等于多少毫米（米制下为 1000）。
    """
    dist = nearest_surface_distance(measured, model_pts)
    density = compute_density(measured, radius_mm / scale)
    inlier, mean_d = sor_outliers(measured, k=sor_k, std_ratio=sor_ratio)

    d_mm = dist * scale
    report = {
        'n_points': len(measured),
        'fitness': fitness,
        'icp_rmse_mm': (icp_rmse * scale) if icp_rmse is not None else None,
        # 噪声（点到理论表面距离，mm）
        'noise_mean_mm': float(d_mm.mean()),
        'noise_std_mm': float(d_mm.std()),
        'noise_rms_mm': float(np.sqrt((d_mm ** 2).mean())),
        'noise_max_mm': float(d_mm.max()),
        'noise_p90_mm': float(np.percentile(d_mm, 90)),
        # 密度（点 / mm^2）
        'density_mean_pmm2': float((density / scale ** 2).mean()),
        'density_std_pmm2': float((density / scale ** 2).std()),
        'outlier_ratio': float(1.0 - inlier.mean()),
    }
    return report, dist, density, mean_d, inlier
