# Figures and tables

The numbers below follow the manuscript. Each figure is available as PNG, SVG and PDF. The links open the PNG and the principal data used to draw it. For comparisons across Python installations, use the PNG pixels or rendered PDF pages. The PDF renderer can write embedded fonts in a different order.

| Figure | Content | Source in this repository |
| --- | --- | --- |
| [1](fig1_architecture.png) | Control loop, descent supervisor, contact clock and paired branching | [Task and controller definitions](../Reproducibility/baseline/data/archived/figure1_contract.json) |
| [2](fig2_decoupling_and_taxonomy.png) | Forecast accuracy, landing outcomes and failure classes in the historical experiments | [Historical metrics](../Reproducibility/baseline/results/metrics.json), [trace manifest](../Reproducibility/baseline/data/archived/trace_manifest.json) |
| [3](fig3_motion_interaction.png) | E2c completion by arm and motion-by-preview contrasts across studies | [Arm counts](../Supplement/data/arm_counts.csv), [cohort effects](../Supplement/data/cohort_effects.csv), [E3 contrasts](../Supplement/data/r02_contrasts.csv) |
| [4](fig4_channel_and_endpoint.png) | Reference-channel contrasts and the gap between qualified first contact and completion | [Channel contrasts](../Supplement/data/r02_contrasts.csv), [endpoint counts](../Supplement/data/r03_arm_endpoints.csv) |
| [5](fig5_sensitivity.png) | Sensitivity to the position gate, mission horizon and recovery height in E4 | [Cohort effects](../Supplement/data/cohort_effects.csv), [paired changes from the 20-scenario reference](../Supplement/data/sensitivity_paired_change.csv) |
| [6](fig6_command_aware_preview.png) | Forecast loss and landing opportunities under privileged command-aware preview in E5 | [Fixed-input losses and landing opportunities](../Reproducibility/baseline/data/archived/figure3_factual_losses_and_opportunities.json) |
| [7](fig7_position_gate_traces.png) | Position eligibility in scenario S-04 under two observation schedules | [Native trace summary](../Reproducibility/baseline/data/archived/figure3_111204_native_trace.json), [guard witnesses](../Reproducibility/baseline/data/archived/guard_witnesses.json), [example trajectories](../Reproducibility/baseline/data/examples) |
| [S1](../Supplement/figures/figS1_control.png) | Acceleration commands and position margins for selected flights | [Control time series](../Supplement/data/historical_control_timeseries.csv) |
| [S2](../Supplement/figures/figS2_historical_interaction.png) | Completion rates and paired contrasts in exploratory cohorts C1 (E2a) and C2 (E2b) | [Counts and intervals](../Reproducibility/baseline/data/archived/figure2_complete_counts_and_intervals.json), [scenario values](../Reproducibility/baseline/data/archived/figure2_identity_values.csv) |
| [S3](../Supplement/figures/figS3_deadline_curve.png) | Completion and paired interaction as the deadline varies from 11 to 13 seconds | [Outcomes by mission horizon](../Supplement/data/deadline_curve.csv) |

## Main-text tables

| Table | Where to find the values |
| --- | --- |
| 1. Study design and sample sizes | Count distinct `case_id` and `scenario` in the [flight index](../Supplement/data/all_flights.csv). The [study identifiers](../Supplement/DATA_DICTIONARY.md#study-identifiers) explain which rows belong to each experiment. |
| 2. Paired motion-by-preview contrasts | For E2a–E2c, see [arm counts](../Supplement/data/arm_counts.csv) and [paired contrasts](../Supplement/data/cohort_effects.csv). For E3, see [channel counts](../Supplement/data/r02_arm_counts.csv) and [R02 contrasts](../Supplement/data/r02_contrasts.csv). The intervals use the scenario as the sampling unit. |
| 3. Fixed-input forecast and preview scores | [E2c forecast scores](../Supplement/data/forecast_scores.csv), [12-node E2c windows](../Supplement/data/c3_node_windows.csv), [E5 forecast scores](../Supplement/data/historical_nodes_forecast_scores.csv). Use the source, mask and horizon specified in the table. |
| 4. Channel outcomes and slowdown endpoint breakdown | [E3 outcomes by channel configuration](../Supplement/data/r02_arm_counts.csv) and [E2c and E3 outcomes by endpoint](../Supplement/data/r03_arm_endpoints.csv). |
| 5. Supervisory descent exits | [Trigger counts](../Supplement/data/historical_F2_counts.csv) and [individual exit events](../Supplement/data/historical_F2_events.csv). The aggregate rows have `grouping=all`. |

The [reproduction instructions](../README.md#redraw-the-figures) draw all ten figures in one run. To draw a selection after setting up the same environment, use the printed figure numbers.

```powershell
& $studyPython .\scripts\generate_main_figures.py --figures 3 4
```
