# 来源与许可

| 资产 | 版本与用途 | 来源与保留说明 |
|---|---|---|
| gym-pybullet-drones | `781e4340fd1a83d643ae8f874b9ec0172d0a99d3`。物理机体 CF2X、CtrlAviary 和 DSLPIDControl。 | 原准入五个 Python 文件及两个资产逐字节转存。原 MIT 许可随附。[仓库固定提交](https://github.com/learnsyslab/gym-pybullet-drones/tree/781e4340fd1a83d643ae8f874b9ec0172d0a99d3) · [原许可](../vendor/gym-pybullet-drones/LICENSE) |
| PyBullet | Python 版本 3.2.5，原机历史 CPython 3.11 x64 安装中的 `.pyd`。二进制指纹 `053fe8e6…f509e`。 | 回查 R35 安装凭据，来源是 conda-forge 的 `pybullet-3.25-py311h3e17986_5.conda`，包 SHA256 `26e79de544949a40cc461ccdad6a5aa6b528929a5178dc5b4315aafdb9fda052`。仓库只收录原有效二进制、发行元数据、地面资产及原许可证。[conda-forge 原发行件](https://conda.anaconda.org/conda-forge/win-64/pybullet-3.25-py311h3e17986_5.conda) · [Bullet 原许可](../vendor/pybullet-win311/pybullet-3.2.5.dist-info/licenses/LICENSE.txt) · [原作者信息](../vendor/pybullet-win311/pybullet-3.2.5.dist-info/licenses/AUTHORS.txt) |
| zlib.dll | 原机有效 `libzlib-1.3.1-hfb9b0fc_ng_233_1`。Windows DLL 产品标记 `1.3.1.zlib-ng`，332,800 B。 | 原安装记录来自 conda-forge `zlib-ng-compat-test` 标签，下载包 SHA256 `34f5182a7320f2661e89f9eecfed69ea6208dc345041264d5e66cea451b22518`。随附原授权。[历史包来源](https://conda.anaconda.org/conda-forge/label/zlib-ng-compat-test/win-64/libzlib-1.3.1-hfb9b0fc_ng_233_1.conda) · [原许可](../vendor/pybullet-win311/zlib_license.md) |
| Python 数值栈 | 原历史 NumPy 1.26.3、SciPy 1.14.1、Gymnasium 0.29.1。独立安装固定绘图和可用的传递依赖版本。 | [完整版本](../requirements.txt)。从 PyPI 取得官方公开发行包。绘图库固定版本与原排版环境有差异，图形样式和散列可能因机器变化，数值重算与图源独立保存。 |
| 本地科学运行和分析源 | 原 M03 原生动力学与 MPC，M04 R88/R91/R108–R111 实际介入与基准实验逻辑。 | [逐文件来源和 SHA256](source_manifest.json)区分原样复制、提取函数和绘图目录调整。移植新代码在 `landing_repro/` 与原生两个适配器中，整体版本由本地 Git 冻结。 |

原目录别名 M04 指平级的 `DISCOVERY_M04`，M03 指原 `D:/项目/UAV-Research-Discovery/DISCOVERY_M03`，ORIGINAL_WINDOWS_RUNTIME 指原 `D:/M01R35/envs/r35_native311_v1`。它们用于溯源。本地复现入口从仓库相对路径加载。上游代码按各自随附许可使用。项目代码、实验数据、私有回执及有版权限制的论文仍按各自的原始权属管理。[R35 两个原安装凭据摘录](runtime_packages.json)
