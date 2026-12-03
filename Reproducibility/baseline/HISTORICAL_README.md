# 移动平台着陆 · 本地复现仓库

这项研究在带观测中断的四旋翼闭环任务中，检验短时目标预测、下降资格与有限时间内完整着陆的关系。仓库内有六批 1,144 条历史任务的完整登记与得分、10 条原始轨迹样例、绘图数值、独立评分器、冻结场景以及原版动力学和控制代码。

从[中文阅读指南](doc/README.md)进入研究资料，从[文献索引](literature/README.md)与[受限全文清单](literature/download_checklist.md)定位来源。原始项目、旧报告和稿件在仓库之外，见[本地总交接](../DISCOVERY_M04/RESEARCH_HANDOFF.md)。

## 1. 用已有证据快速复现

以下命令以仓库根目录为当前目录，适用于有 CPython 3.11 的 Windows PowerShell。已在新建的隔离环境中使用 CPython 3.11.18 验证。此项目本机只在原科研环境找到 3.11 时，可用 `& 'D:/M01R35/envs/r35_native311_v1/Scripts/python.exe' -m venv .venv` 创建新环境，该命令只读取原解释器。如果使用系统 3.11，也可执行以下命令。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -X utf8 -m landing_repro plan --round all
.\.venv\Scripts\python.exe -X utf8 -m landing_repro verify --out build/verification.json
.\.venv\Scripts\python.exe -X utf8 -m landing_repro metrics --out build/metrics.json
.\.venv\Scripts\python.exe -X utf8 -m landing_repro figures --out build/figures
```

本次下载使用公开 Python wheels。新环境约 322 MB。快速核验、指标和绘图使用已有数据、已保存拟合系数及冻结区间，零原生仿真、求解、拟合或训练。输出用新名字写入，重复运行可改用 `build/second` 等路径。结果核验点包括 R88 名义 31/48 对 31/48、R92 名义 57/96 对 55/96、R110/R111 交互 +45/+35 个百分点，以及 R111 K 的 3/5 机会修复。

| 入口 | 预期产物 |
|---|---|
| `plan` | 六批原始身份、合同及任务数，合计 1,144 条。加 `--list` 得到全部精确 case ID。 |
| `verify` | 10 条样本的原始哈希与独立评分、两个 R111 分叉的共同前态与原用预测、精确来源核验及重算检查。 |
| `metrics` | 逐分层配对、基础身份方向、原门、地标损失、机会列表。输出 JSON。重新算术汇总原保存的逐身份值，重采样区间复用原冻结结果。 |
| `figures` | 图 1 任务设计、图 2 运动交互、图 3 修复与持续失败，各一份 PNG 和 SVG，加图形 SHA256 清单。 |

[实际通过的核验记录](provenance/checks/README.md) · [重算指标](results/metrics.json) · [三图](results/reference_figures/)

### 查看单条原始轨迹与核对完整历史库

```powershell
.\.venv\Scripts\python.exe -X utf8 -m landing_repro raw-score --case R111_111204_LL_LK
.\.venv\Scripts\python.exe -X utf8 -m landing_repro verify --archive-root ../DISCOVERY_M04 --out build/verification_with_archive.json
```

第一条在独立仓库内即可运行，预期首次接触 2697 步、完整结束 2853 步。第二条需要同级原项目 `DISCOVERY_M04` 的只读副本，或通过 `--archive-root` 指定获授权的位置。[轨迹清单](data/archived/trace_manifest.json)提供全部 1,144 条 NPZ 和 JSON 的相对路径、原始 SHA256 和预期评分。完整 NPZ 共 974,657,411 B，仍在原项目，本仓库只复制了 10 条样例。有权限的协作者可按清单从原归档取得剩余样本。批量验证此次确实逐条打开、校验哈希并重做评分。每个样本的分母与历史台账相同，访问范围只包含已有成绩并列入本交付的轨迹。

## 2. 重新执行完整原生仿真

原生入口要求 Windows x64、CPython 3.11、Microsoft Visual C++ x64 运行库和上述隔离依赖。仓库内保存原实际 PyBullet 3.2.5 的 Windows `.pyd`、原 `zlib.dll` 和最小必要资产，在此机核验过导入与哈希。URDF 路径使用纯 ASCII 中转目录，已有同名资产会先校验字节。底座源码、许可和二进制来源见[来源与许可](provenance/SOURCES_AND_LICENSES.md)。

```powershell
.\.venv\Scripts\python.exe -X utf8 -m landing_repro native-preflight --assets D:/UAV-Landing-Repro-Assets --out build/native_preflight.json
```

下面三条是供后续复现使用的实际仿真命令。第一条是一条既有任务的完整回放入口，第二条为完整 R111，第三条为六个原冻结名单的完整回放。三个输出路径各自独立。按需求选用，连续执行会重新运行其中的重叠任务。每一条启动时都要使用全新的输出目录。

```powershell
.\.venv\Scripts\python.exe -X utf8 -m landing_repro simulate --round R111 --case R111_111204_LL_LK --assets D:/UAV-Landing-Repro-Assets --out runs/R111_111204_LL_LK --wall-minutes 10
.\.venv\Scripts\python.exe -X utf8 -m landing_repro simulate --round R111 --assets D:/UAV-Landing-Repro-Assets --out runs/R111 --wall-minutes 60
.\.venv\Scripts\python.exe -X utf8 -m landing_repro simulate --round all --assets D:/UAV-Landing-Repro-Assets --out runs/full --wall-minutes 120
```

执行路径使用原 `native8.one_episode`、原下层 SLSQP、共享估计器和封装后的各轮历史干预。程序串行写入 `raw/`、`ledger/episode_attempts.jsonl`、`ledger/scores.jsonl`，以 `summary.json` 记录计划、成功落盘数、旧评分逐条一致数和本次实测 CPU/墙钟。退出上限在每个 episode 入口检查，中止可用 Ctrl+C 并检查已保存的账与结果。若要补一个既有 case，可使用 `--case` 写到新目录。R92 为原 R91 的独立评分，重新评分走上一节的只读命令。

历史同机的六批物理执行累计约 **701.84 秒墙钟、682.88 进程树核秒**，成功物理作业中采样峰值 RSS 约 196 MB，GPU 0。这些历史数字未合计失败登记和单独审计，相关成本和失败另列于[原退出凭据摘要](provenance/historical_costs.json)。完整重放可按约 12 分钟原运行参考和 5 GB 输出预留估算。新启动器的压缩、磁盘及跨机器耗时尚无实际完整重放测量。

**交付核验范围。** 已实际完成环境、CLI、冻结计划、原轨迹独立评分和绘图核验。新启动器的完整闭环运行记为 `NOT_RUN`，其物理重放与原输出逐位等价仍未验证。10 条样本以外的原文件可借原项目完整核对。本地 Git 没有设置远端。

## 3. 归属和文件索引

- [场景与五路种子](config/rosters.json) · [接触与任务时钟](data/archived/figure1_contract.json)
- [原代码及数据指纹](provenance/source_manifest.json) · [来源与许可](provenance/SOURCES_AND_LICENSES.md)
- [分析与独立评分](landing_repro/) · [原生动力学和控制](source/native/)
- [真正观察到的研究结果及边界](doc/04_我们发现了什么.md) · [原判据和反证](doc/06_反证与适用边界.md)
