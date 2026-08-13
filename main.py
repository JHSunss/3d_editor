"""角钢激光点云质量评估入口。

流程：读 LAS -> 生成角钢理论模型 -> 粗配准 + 精配准 -> 评估噪声/密度/离群点
      -> 打印报告并输出图与着色点云。

示例（LAS 单位为米，角钢 L50x50x5）：
    python main.py --las path/to/angle.las
    python main.py --las a.las --leg-width 50 --leg-thickness 5 --scale 1000
"""

import argparse
import os

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

import model
import register
import evaluate


def load_las(path):
    import laspy
    las = laspy.read(path)
    pts = np.vstack([las.x, las.y, las.z]).T
    return pts[np.isfinite(pts).all(axis=1)]


def parse_args():
    p = argparse.ArgumentParser(description='角钢点云质量评估')
    p.add_argument('--las', required=True, help='输入 LAS/LAZ 点云路径')
    p.add_argument('--leg-width', type=float, default=50.0, help='腿宽(mm)')
    p.add_argument('--leg-thickness', type=float, default=5.0, help='腿厚(mm)')
    p.add_argument('--length', type=float, default=5000.0, help='理论模型长度(mm)')
    p.add_argument('--spacing', type=float, default=1.0, help='模型表面采样间距(mm)')
    p.add_argument('--scale', type=float, default=1000.0,
                   help='每 1 个 las 坐标单位等于多少毫米（米制=1000）')
    p.add_argument('--search-step', type=float, default=5.0,
                   help='粗配准绕主轴角度搜索步长(度)')
    p.add_argument('--max-corr', type=float, default=0.05,
                   help='ICP 最大对应距离(las 单位)，噪声大时调大')
    p.add_argument('--max-iter', type=int, default=200, help='ICP 最大迭代次数')
    p.add_argument('--density-radius', type=float, default=10.0,
                   help='点密度统计邻域半径(mm)')
    p.add_argument('--sor-k', type=int, default=20, help='离群点判定 k 近邻数')
    p.add_argument('--sor-ratio', type=float, default=2.0, help='离群点判定 std 倍数')
    p.add_argument('--out-dir', default='./output', help='输出目录')
    p.add_argument('--export', action='store_true',
                   help='导出配准后带噪声着色的点云(ply)，便于回 CloudCompare 查看')
    return p.parse_args()


def plot_histograms(dist_mm, density_pmm2, out_path):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    axes[0].hist(dist_mm, bins=80, color='#4C78A8')
    axes[0].set_xlabel('distance to nominal surface (mm)')
    axes[0].set_ylabel('count')
    axes[0].set_title('Noise (point-to-surface distance)')
    axes[1].hist(density_pmm2, bins=80, color='#F58518')
    axes[1].set_xlabel('density (points / mm^2)')
    axes[1].set_ylabel('count')
    axes[1].set_title('Local point density')
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def export_colored(aligned, dist_mm, out_path):
    import open3d as o3d
    # 距离 -> 蓝(小) 到 红(大) 的颜色映射
    vmin, vmax = np.percentile(dist_mm, 1), np.percentile(dist_mm, 99)
    t = np.clip((dist_mm - vmin) / (vmax - vmin + 1e-9), 0.0, 1.0)
    colors = np.stack([t, 0.2 * (1 - t), 1 - t], axis=1)
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(aligned)
    pcd.colors = o3d.utility.Vector3dVector(colors)
    o3d.io.write_point_cloud(out_path, pcd)


def main():
    args = parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    print('>> 读入点云 ...')
    pts = load_las(args.las)
    print(f'   点云点数: {len(pts)}')

    s = args.scale
    print('>> 生成角钢理论模型 ...')
    model_pts, model_nrm = model.generate_angle_pointcloud(
        leg_width=args.leg_width / s,
        leg_thickness=args.leg_thickness / s,
        length=args.length / s,
        spacing=args.spacing / s)
    print(f'   模型点数: {len(model_pts)}')

    print('>> 粗配准 (PCA + 角度搜索) ...')
    T_init, theta, cost = register.coarse_register(
        pts, model_pts, search_step_deg=args.search_step)
    print(f'   最优绕轴角: {theta:.1f} deg, 粗代价: {cost*1000:.2f} mm')

    print('>> 精配准 (ICP) ...')
    T, fitness, rmse = register.fine_register(
        pts, model_pts, model_nrm, T_init,
        max_corr_dist=args.max_corr, max_iter=args.max_iter)
    print(f'   fitness: {fitness:.4f}, inlier_rmse: {rmse*1000:.2f} mm')

    print('>> 变换实测点并评估 ...')
    aligned = (T[:3, :3] @ pts.T).T + T[:3, 3]
    report, dist, density, mean_d, inlier = evaluate.make_report(
        aligned, model_pts, scale=s,
        fitness=fitness, icp_rmse=rmse,
        radius_mm=args.density_radius, sor_k=args.sor_k, sor_ratio=args.sor_ratio)

    # 输出报告
    print('\n================ 评估报告 ================')
    print(f'点云点数            : {report["n_points"]}')
    print(f'配准 fitness        : {report["fitness"]:.4f}')
    if report['icp_rmse_mm'] is not None:
        print(f'ICP 残差 RMS        : {report["icp_rmse_mm"]:.3f} mm')
    print('--- 噪声 (点到理论表面距离) ---')
    print(f'  均值              : {report["noise_mean_mm"]:.3f} mm')
    print(f'  标准差            : {report["noise_std_mm"]:.3f} mm')
    print(f'  RMS               : {report["noise_rms_mm"]:.3f} mm')
    print(f'  90 分位           : {report["noise_p90_mm"]:.3f} mm')
    print(f'  最大值            : {report["noise_max_mm"]:.3f} mm')
    print('--- 点密度 ---')
    print(f'  均值              : {report["density_mean_pmm2"]:.4f} 点/mm^2')
    print(f'  标准差            : {report["density_std_pmm2"]:.4f} 点/mm^2')
    print('--- 离群点 ---')
    print(f'  离群点比例        : {report["outlier_ratio"]*100:.2f} %')
    print('==========================================\n')

    # 保存图
    hist_path = os.path.join(args.out_dir, 'noise_density_hist.png')
    plot_histograms(dist * s, density / s ** 2, hist_path)
    print(f'已保存直方图: {hist_path}')

    if args.export:
        ply_path = os.path.join(args.out_dir, 'aligned_colored.ply')
        export_colored(aligned, dist * s, ply_path)
        print(f'已导出着色点云: {ply_path}')

    # 保存报告 json
    import json
    rpt_path = os.path.join(args.out_dir, 'report.json')
    with open(rpt_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f'已保存报告: {rpt_path}')


if __name__ == '__main__':
    main()
