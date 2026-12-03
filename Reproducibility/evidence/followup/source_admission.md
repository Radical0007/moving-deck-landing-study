# 时限与评分的源码核查

源根目录为上级的 `Drones_Final_Submission/Reproducibility`。本轮仅解析数组和 JSON。所有源码证据均可用以下命令复查。

~~~powershell
rg -n 'DURATION|range\(DURATION\)|random.default_rng|contact_tick|unsafe_nonfinite' ../Drones_Final_Submission/Reproducibility/extension/flight.py
rg -n "config\['ticks'\]|config\['margin'\]|config\['height'\]" ../Drones_Final_Submission/Reproducibility/extension/run.py
rg -n 'RAMP=|OBS_PERIOD=|OUTER_PERIOD=|INNER_PERIOD=' ../Drones_Final_Submission/Reproducibility/source/native/native8.py
rg -n 'stable|severe|first_ok|touchdown_valid' ../Drones_Final_Submission/Reproducibility/landing_repro/score_native.py
~~~

| 环节 | 实际依赖与可验证字段 |
|---|---|
| 任务设置 | `extension/freeze.py` 固定三个时限相同的门宽 0.18 m、恢复高度 0.70 m、20 个场景、两种失测时序与四个分臂。12 秒参考来自 C3 的前 20 个固定场景，共 160 条，在唯一任务表中各出现一次。 |
| 时限来源 | `extension/run.py:66` 将 ticks 绑定给飞行循环的 DURATION。各条旧作业另有主机墙钟访问门。后者控制程序准入，与仿真的 11/12/13 秒任务时限分开。 |
| 外生输入 | `extension/flight.py:25` 的噪声数组长度依赖 DURATION，以单独的固定种子生成；横向初值和平台初相分别用另两个独立 RNG。释放函数只读取 EE/LL 和当前 tick。数组长度依赖真实存在，潜势噪声前缀能否相等留给已保存数组检验。 |
| 平台与估计 | `extension/episode_driver.py` 的驱动使用时钟、相位及分支时刻，调用 `motion110.motor_value`。估计器从已释放观测更新；同一拟合的 CA/CV 生成 MPC 的位置及速度参考。真实驱动相位不作为在线估计或 MPC 的输入。 |
| 控制与监督 | `source/native/filters7.py:11` 与 `landing_repro/operators.py` 固定 12 个预见点。MPC 目标、约束、热启动和求解失败回退见 `control7.py`，均未取得任务剩余时长。监督器读取当前时钟、观测年龄、资格累计时间、速度、估计位置及恢复高度。 |
| 执行终点 | `extension/flight.py:54` 从 0 到 DURATION−1 发出命令。每次命令 k 对应状态 k+1，首次平台接触属于该步后时钟。触地后继续推进到任务时限，按原曲线停桨。只有非有限转速或步后状态可触发数值提前终止。确实提前且超出可观察范围的记录不能外推。 |
| 原生评分 | `landing_repro/score_native.py` 从原生接触几何取首次接触，按顶面、步后水平误差及倾角、步前相对速度核验。零转速命令从 c+36 起，首个相应支撑状态为 c+37。同时满足顶面接触、横向距离≤0.18 m、相对水平速度≤0.15 m/s、四个已施加转速均为零的 120 个连续状态才满足支撑。正常合同下最早完成 c+156。严重事件覆盖整个评分前缀，后续严重事件可能撤销已经取得的成功。 |
| 归档可见度 | 联合状态、平台驱动与相位、潜势噪声、释放索引、实际采用测量、估计均值及保存的协方差与混合权重、拟合样本索引摘要/系数、MPC 真实消费的预测序列、求解状态/残差、监督前后状态、内环参考/命令、实际 RPM、全部接触与见证均可比较。拟合历史来自相同发布记录和有界保留规则。求解器私有工作区和每个滤波器全部内部矩阵未序列化。各次求解的墙钟不属于飞行状态，`outer` 保留前 22 列，独立的耗时列在 `solver_outer` 末列。 |

源构造显示时限控制循环和潜势数组长度，在线算法不接收剩余任务时间。只在现场归档核对后，才能判断数组长度和独立运行是否造成实际前缀差异。所有重算使用原飞行编号。没有追加场景、调门槛、重采样区间或新显著性检验。
