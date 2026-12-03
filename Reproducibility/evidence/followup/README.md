# 民用移动平台着陆后续研究

[从三轮中文研究结果开始](findings.md)。本目录包含 320 条新增闭环仿真飞行和两项既有轨迹检验，考察移动平台运动、预见方式和评分时限怎样共同影响完整着陆。

原科研网页已完成终审，接纳为既有研究的补充实证。查阅 [四项核心证据与原始入口](evidence_index.md) 或 [最终判定](decision.json)。

| 阅读目的 | 入口 |
|---|---|
| 查看实验结果和两幅共用时间轴的图 | [研究报告](report.md) · [图](deadline_evidence.png) |
| 查每一例触地与完整着陆的间隔 | [逐条事件时钟](LF-R01-A01-J0001/long_trajectory_clocks.json) |
| 核对每个场景、预测方式及观测时序 | [任务索引](LF-R01-A01-J0001/input_cases.json) · [配对块](LF-R01-A01-J0001/matched_blocks.json) |
| 追溯协议、来源、作业及网页裁决 | [原始授权](AUTHORIZATION.md) · [当前状态](STATE.md) · [研究协议](protocol.json) · [旧资产入口](sources.md) |
| 核对读到的原始证据和原生评分 | [源码与评分时钟](source_admission.md) · [文件哈希与独立核对记录](derived_verification.json) |

在本目录运行 `python -B verify_report.py` 可直接从已交付结果核对关键数字。此命令只依赖 Python 3.11 标准库。已保存的运行身份及复现命令见 [研究报告](report.md)。`python -B plot_result.py` 可用现有 Matplotlib 和 NumPy 从逐时刻数据重新出图。

## 20 个新场景中的闭环反证

八臂实验对同一合法预测状态分别改变未来位置与未来速度使用的加速度。全部 320 条真实任务已完成并独立评分。12 秒内，名义运动的完整加速度预见为 25/40、匀速预见为 12/40；减速运动分别为 21/40、17/40。原速度通道主导判断未获支持。

| 阅读目的 | 入口 |
|---|---|
| 新场景、强对照、独立样本、配对结果、反证与边界 | [八臂着陆研究报告](channel-audit/report.md) |
| 20 行场景矩阵、毛增毛失、逐个严格见证 | [可复算摘要](channel-audit/report_summary.json) · [摘要导出入口](channel-audit/export_report.py) |
| 场景和随机种子、采集记录、全部原始轨迹 | [冻结名单](LF-R02-E01/roster.json) · [320 条原始记录索引](LF-R02-E01/LF-R02-E01-J0001/flights.jsonl) |
| 原审计失败和只读修订、全部统计 | [原故障](LF-R02-E01/incident.md) · [只读冻结](channel-audit/audit_freeze.json) · [全部指标](channel-audit/LF-R02-A01-J0001/metrics.json) |
| 原网页裁决、投递和相邻回复 | [科研对话绑定](web/binding.json) · [只读授权](web/LF_DECISION_003.txt) · [本轮上报全文](web/R02_A01_report.txt) · [最近状态](STATE.md) |

## 两批场景为何给出不同结论

在全部旧 40 场景和新 20 场景的 480 条既有真实飞行中，晚触地贡献了 20 个百分点效应差中的 12.5 个，另外 7.5 个来自观察期内能否合格触地。固定裕量匹配后仍有 25 个百分点的效应差。完整数据、两项事前反证条件和实际结论见 [跨场景组研究报告](cross-cohort/report.md)。

[对照图](cross-cohort/contact_gap.png) · [全部接触配对](cross-cohort/paired_contacts.json) · [数据与来源指纹](cross-cohort/LF-R03-A01-J0001/inputs.json) · [独立核验](cross-cohort/independent_export_check.json) · [终审上报全文](web/R03_report.txt)
