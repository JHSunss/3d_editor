"""实测点云到角钢理论模型的自动配准。

分两步：
1. 粗配准：PCA 对齐主轴（长度方向），再绕主轴做角度搜索对齐截面朝向；
2. 精配准：Open3D 点到平面 ICP。
"""

import numpy as np
from scipy.spatial import cKDTree
import open3d as o3d


def _rotation_x(angle_deg):
    a = np.radians(angle_deg)
    c, s = np.cos(a), np.sin(a)
    return np.array([[1.0, 0.0, 0.0],
                     [0.0, c, -s],
                     [0.0, s, c]])


def coarse_register(measured, model_pts, search_step_deg=5.0, max_pts=20000):
    """粗配准：返回 4x4 齐次变换，使 measured 对齐到 model_pts 坐标系。

    思路：PCA 求主轴对齐到 x -> 绕 x 角度搜索最小化点到模型最近距离。
    等边角钢绕长度轴有 90 度对称，角度搜索 [0,360) 足够鲁棒。
    """
    # 角度搜索用下采样点加速
    rng = np.random.default_rng(0)
    if len(measured) > max_pts:
        sample_idx = rng.choice(len(measured), max_pts, replace=False)
    else:
        sample_idx = np.arange(len(measured))

    center = measured.mean(axis=0)
    centered = measured - center

    # PCA：主轴（最大特征值方向）即长度方向
    cov = (centered.T @ centered) / len(centered)
    eigval, eigvec = np.linalg.eigh(cov)  # 升序，列为单位主成分
    # 主轴放第一行，剩余两列对应截面方向
    R_pca = np.vstack([eigvec[:, -1], eigvec[:, 0], eigvec[:, 1]])
    if np.linalg.det(R_pca) < 0:
        R_pca[0] = -R_pca[0]  # 保证右手系

    aligned = (measured - center) @ R_pca.T  # 质心在原点，主轴沿 x

    # 模型点云质心也平移到原点，保证 yz 截面质心对齐
    model_c = model_pts - model_pts.mean(axis=0)
    tree = cKDTree(model_c)

    sample = aligned[sample_idx]

    best_theta = 0.0
    best_cost = np.inf
    for theta in np.arange(0.0, 360.0, search_step_deg):
        rot = sample @ _rotation_x(theta).T
        cost = np.mean(tree.query(rot)[0])
        if cost < best_cost:
            best_cost = cost
            best_theta = theta

    R_total = _rotation_x(best_theta) @ R_pca
    t_total = -R_total @ center

    T = np.eye(4)
    T[:3, :3] = R_total
    T[:3, 3] = t_total
    return T, best_theta, best_cost


def fine_register(src_pts, tgt_pts, tgt_normals, init_transform,
                  max_corr_dist=0.05, max_iter=200):
    """精配准：Open3D 点到平面 ICP。

    source = 实测点云（被变换），target = 理论模型点云（固定，带法向）。
    返回 (变换矩阵 4x4, fitness, inlier_rmse)。
    """
    source = o3d.geometry.PointCloud()
    source.points = o3d.utility.Vector3dVector(
        np.ascontiguousarray(src_pts, dtype=np.float64))
    target = o3d.geometry.PointCloud()
    target.points = o3d.utility.Vector3dVector(
        np.ascontiguousarray(tgt_pts, dtype=np.float64))
    target.normals = o3d.utility.Vector3dVector(
        np.ascontiguousarray(tgt_normals, dtype=np.float64))

    reg = o3d.pipelines.registration.registration_icp(
        source, target, max_corr_dist, init_transform,
        o3d.pipelines.registration.TransformationEstimationPointToPlane(),
        o3d.pipelines.registration.ICPConvergenceCriteria(max_iteration=max_iter),
    )
    return reg.transformation, reg.fitness, reg.inlier_rmse
