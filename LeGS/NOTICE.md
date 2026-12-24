# 源码来源与适配记录

## 方法来源

- LeGS 基于 [AaronNZH/LeGS 的固定提交 c2c62100a9af593c8507fa735917c3e4ecb3cc85](https://github.com/AaronNZH/LeGS/tree/c2c62100a9af593c8507fa735917c3e4ecb3cc85)。论文为 Zhenhua Ning 等的 [Beyond Heuristics: Learnable Density Control for 3D Gaussian Splatting](https://arxiv.org/abs/2605.00408)。原有 11 维状态、策略优化、图像损失和密度控制训练顺序保留。
- v1 至 v5 为研究用改动。v5 的互补视角选择参考了 [ROI-GS: Interest-based Local Quality 3D Gaussian Splatting](https://arxiv.org/abs/2510.01978) 的问题设定。此处只改变部分常规训练照片的抽样和顺序，训练一个场景模型。
- 相关上游还包括 [Graphdeco 3D Gaussian Splatting](https://github.com/graphdeco-inria/gaussian-splatting) 与 FastGS。原始作者的署名及许可保留在文件头和许可文件中。

## 移植范围

这是五个正式方法的统一接入版。原试验中绑定场景编号、相机总数、固定像素宽高、磁盘位置、历史检查点和特定 GPU 的部分，改为按清单、相机和运行目录确定。v4 与 v5 不需要历史分叉点或其他版本的 PLY。v5 固定使用先导试验选出的 D 分支，避免在每个新场景上利用测试图重选分支。历史训练监控器、可视化和原始数据不在发行包内。

- 原版 torch-scatter 的两种第 0 维聚合以 PyTorch 的 scatter_add_ 与分母计数实现，未引入需要额外匹配 CUDA 的轮子。
- 五版共用带边缘图块修正的光栅器。在保留原始敏感度的同时，额外通道支持正的逐像素权重和负的可见性投影。v4 的虚拟重合成核对不足整块的图像边缘保留完整 warp。光栅器导出 ABI 标记，防止 v4 误读其他构建的内部缓冲区。
- 仅使用二进制 PINHOLE 快照，按冻结的文件名顺序分割。正式结果的全图与 ROI 评价通过外部冻结工具完成。可选的高度分组是跨场景适配，需要在结果中注明。
- 相同种子约束 Python、NumPy 和 Torch 抽样。并行浮点归约、GPU 及工具链差异会造成变化。请根据独立重复的方差判断小差异。

## 许可文件

保留各上游的适用条款。Gaussian Splatting 相关代码受其研究和非商业使用条款约束，请连同以下原文阅读。

| 内容 | 许可或出处 |
|---|---|
| LeGS 所带的 FastGS 许可 | [LICENSE](LICENSE) |
| Inria 与 MPII 的 Gaussian Splatting 源码及衍生部分 | [LICENSE_ORIGINAL.md](LICENSE_ORIGINAL.md) |
| 可微光栅器 | [LICENSE.md](submodules/diff-gaussian-rasterization_fastgs/LICENSE.md) |
| Simple KNN | [LICENSE.md](submodules/simple-knn/LICENSE.md) |
| Fused SSIM | [LICENSE](submodules/fused-ssim/LICENSE) |
| GLM 头文件 | [copying.txt](submodules/diff-gaussian-rasterization_fastgs/third_party/glm/copying.txt) |
| PlenOctree 球谐函数与 stb 头文件 | [sh_utils.py](utils/sh_utils.py) 和 [stbi_image_write.h](submodules/diff-gaussian-rasterization_fastgs/third_party/stbi_image_write.h) 文件中的通知 |
