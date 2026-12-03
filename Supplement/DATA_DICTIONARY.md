# Supplementary data dictionary

Start with the [flight index](data/all_flights.csv) for all 2,744 simulated flights. Join flight-level tables by `case_id` to follow an individual flight. Count distinct `scenario` values in this index to recover the 178 independent scenarios. The [table catalog](data_catalog.json) gives the row keys and SHA-256 digest for each CSV.

In the catalog's `source` field, paths starting with `scripts/`, `baseline/`, `evidence/` or `provenance/` are relative to the [reproducibility directory](../Reproducibility). The `Raw/` directory is at the repository root. Standalone CSV filenames refer to the supplementary data tables.

All CSVs use UTF-8 with a header. Physics times are integer ticks at 240 Hz unless a column specifies seconds. Empty numeric fields mean the event or measurement was unavailable. A recorded zero is a value. The experimental unit is the scenario. A block pairs flights within a scenario and observation schedule, conditional on the approach policy in B. One scenario can appear in two schedules and several settings.

## Study identifiers

Table 1 of the manuscript uses E1–E5. The CSVs and raw archives retain the identifiers assigned when each experiment was run.

| Manuscript | Archive identifier | Scenarios | Distinct flights added |
| --- | --- | --- | ---: |
| E1a / E1b | A1 / A2 | 18 / 40 | 144 / 480 |
| E1c, pilot / main | B0 / B1 | 10 / 30 | 80 / 240 |
| E2a / E2b | C1 / C2 | 10 / 10 | 80 / 80 |
| E2c | C3 | 40 | 320 |
| E3 | R02 | 20 | 320 |
| E4 | Sensitivity, settings S1–S6 | First 20 from E2c | 960 |
| E5 | D, command-aware arms | Same 10 as E2b | 40 |

The rows sum to 2,744 flights. E4 and E5 reuse scenario seeds. R01 rescores deadlines on saved trajectories. R03 compares endpoints on 480 existing constant-velocity and constant-acceleration flights from E2c and E3. Both offline analyses reuse flight IDs. In the R02 source files, the two channel bits indicate acceleration in the position and velocity references, respectively.

## Baseline and extension tables

| File in `data/` | Row key and interpretation |
|---|---|
| `flight_outcomes.csv` | One row per `case_id` for the 2,424 historical and extension flights. The equivalent compound key is cohort, setting, scenario, schedule, motion and preview. `Y` is the full-horizon binary endpoint. `failure` is empty on completion. `reached_branch` and `exposed` indicate a scheduled fork and actual application of an admitted post-fork forecast. First-reference divergence in A1 has a separate column. |
| `flight_event_solver.csv` | Same case key. First exit, number of exits, occupied recovery seconds, qualifying contact, possible and achieved support headroom, maximum consecutive supported states, solver calls/status/fallbacks, measured solve time and drive-error sums. `completion_tick` resides in the outcomes table. Empty contact or completion times are never replaced by the deadline. |
| `allocation_exposure.csv` | Cohort × setting × motion × schedule × preview. Separate counts for assigned, reached, exposed, completed, six exclusive failure classes and independent severe flags. D reuses C2's four conventional arms, marked `reuses_C2=1`. Ignore these marked rows when counting distinct flights. |
| `c3_scenarios.csv`, `scenario_interactions.csv` | One row per cohort or setting and scenario. Binary outcomes for both schedules and all four arms, followed by schedule-averaged effects on the fraction scale. `Gamma` is present for sensitivity settings only. The 20 reference scenarios are a repeated view of C3. |
| `arm_counts.csv`, `cohort_effects.csv`, `sensitivity_paired_change.csv` | Counts and percentages by arm, scenario-bootstrap contrasts by cohort, and six paired changes from the identical first-20 reference. Columns ending in `_pp` are percentage points. Sign counts and leave-one-out limits refer to independent scenarios. |
| `forecast_coverage.csv`, `forecast_scores.csv`, `forecast_ordering.csv` | Cohort × regime × input-source policy × target mask × horizon, with an additional operator in the scores table. All masks report allocated and eligible scenarios/blocks, candidate/valid landmark counts and mutually exclusive exclusions. The ordering table explicitly tabulates CA minus CV at 120 ticks and over the complete 12-node window, including each source and mask. |
| `historical_nodes_forecast_coverage.csv`, `historical_nodes_forecast_scores.csv`, `historical_shadow_validation.csv` | Additional all-node and complete-window A1/A2 realized forecasts and fixed-input D analyses on CA, CV and K sources. D masks vary the endpoint limit and contact screen. The original 480 D anchors and 4,188 valid model–horizon losses were verified against native trajectories. |
| `deadline_prefix_pairs.csv`, `deadline_prefix_fields.csv` | Per scenario × schedule × arm × pair of deadlines, and comparison × logged field. A short run includes states 0 through H and controls 0 through H−1. Wall-clock solve duration is omitted. The three comparisons each contain 160 flights. |
| `deadline_scenario_grid.csv`, `deadline_curve.csv` | Per scenario × schedule × horizon tick with four binary outcomes, and 481 aggregate horizons at ticks 2640 through 3120 inclusive. Counts are out of 40 blocks. All horizons reuse the same 20 scenarios. |
| `prefix_blocks.csv`, `prefix_fields.csv` | Per cohort × configuration × scenario × schedule × approach, and per cohort × field. Comparisons use one representative against the remaining arms, exact numeric equality and equal NaN locations. When the assigned branch is unreached the whole available common path is compared. |
| `reconstructed_prefix_states.csv` | One representative case per B/C/D or sensitivity block. Stores the boundary, checks against logged outputs, maximum discrepancies and SHA-256 of reconstructed model, optimizer and PID state. A1/A2 carry the original controller digests in `prefix_fields.csv`. |
| `solver_by_arm.csv`, `drive_tracking.csv`, `flight_event_summary.csv` | Per setting/cohort × regime × preview, with measurement name in the event table. Timing has its own measured-call denominator. Force-limited rail tracking pools post-branch pre-contact ticks. Recovery is integrated over held intervals. First-exit, qualified-contact and completion quartiles are conditional on their listed event counts. |
| `historical_F2_*.csv`, `historical_control_*.csv`, `historical_paired_counts.csv` | Original event-level, flight-level, control and concordance tables. Repeated F2 exits identify the flight and tick. Table 5 of the manuscript uses the aggregate trigger counts. |
| `execution_times.csv`, `protocol_inventory.csv`, `historical_gate_definitions.csv`, `protocol_decisions.csv` | Original UTC episode starts and measured elapsed seconds, file-level protocol hashes, source-language gate definitions, and original decision flags. The calculated end timestamp is start plus the recorded duration, not an independently logged stop time. |
| `reference_verification.csv` | One row per printed reference (1–22), with checked primary record and any byline or publication-status note. |

## Symbols and missing events

In A the preview strings identify the assigned history or propagator. In B, the first and second letters specify the approach and descent preview. In C/D and S, NC/NV are nominal CA/CV, LC/LV are transition CA/CV, and NK/LK are the two command-aware arms. The manuscript uses T for the transition and reserves “low” for the historical constant-frequency condition. EE/EL/LE/LL select early or late starts for the two blackouts. All arms retain their original machine identifiers.

`tR` is the second reacquisition. `tD` and `branch_tick` give the descent latch and first consuming update where applicable. A does not use a descent latch. A1/A2 consume their change at reacquisition. No first contact leaves `first_contact_tick` empty. No qualifying completed outcome leaves `completion_tick` empty. The four severe bits can coexist mathematically with a failure class. In the frozen records all severe bits were zero.

## Forecast scoring

Equation (14) calls the realized-path loss `L_path` and the fixed-input loss `L_fix`. The supplement and the archived scoring code use the earlier labels `L_A` and `L_D`, respectively. The CSV column is `normalized_loss` in both cases.

A uses the sum of squared position and velocity errors divided by their respective squared scales, 0.18 m and 0.30 m/s. D and the extension use half that sum. Component columns are mean vector norms. At a single horizon the tracking-weighted score is 4 times squared position error plus 2 times squared velocity error. Horizon code 0 in the extension denotes all twelve 20-tick nodes. Its scalar columns are terminal-double-weighted node averages on complete windows. In A1 all valid endpoints are pooled. Other studies average landmarks within available schedules, schedules within scenarios, and then scenarios equally.

The A `common_realized` mask begins with each arm's prescribed realized forecast, retaining fallbacks. Its reason order is missing fork, competing contact, deadline, missing outer update and other arm missing. The D registered mask reproduces the stored reason for each six-landmark, three-horizon evaluation, using the target cutoff K_H−156. Extension masks distinguish precontact, available target state, branch only and latest feasible precontact. Their reason priority is missing branch, absent update, unavailable fit, deadline and then contact. Denominators recombine exactly in each coverage row.

`support_margin_s` is (K_H−156−c)/240 for a qualified first contact. `actual_support_headroom_s` is (K_H−completion_tick)/240 among completed flights. Negative potential headroom means that contact came too late. `longest_support_ticks` counts the longest qualifying zero-command streak. The endpoint recomputes severe events through the requested horizon.


## Integrated flight ledger and follow-up exports

A mission of `H` seconds ends at tick `K_H = 240 H`. Probabilities and scenario contributions use fractions unless a column specifies percentages or percentage points (`_pp`). The original `flight_outcomes.csv` covers 2,424 flights. The integrated index adds the 320 R02 flights.

| Export | Definition and units |
|---|---|
| `all_flights.csv` | Single index of 2,744 distinct simulated flights. Join `flight_outcomes.csv` or `r02_flights.csv` by `case_id`. C3/sensitivity identities recur across settings. R02 scenario IDs are disjoint. Binary endpoint, qualification and severe flags use 0/1. |
| `r01_deadline_pairs.csv` | All 480 comparisons. The short and long cutoffs are seconds, first physical contact is a tick on the long trace, and its binary qualification refers to that first contact. The contact band is populated for a changed outcome only. No contact is an empty tick. `by_short` includes equality. |
| `r01_transitions.csv` | Four paired outcome counts (short Y first), then the gains partitioned by contact time. `All` sums the four arms within the same horizon pair. Each arm has 40 EE/LL schedule blocks from 20 scenarios. |
| `r02_flights.csv`, `r02_arm_counts.csv` | All 320 recorded assignments, including failed landings. Arm prefix N/L is nominal/slowdown; following bits specify acceleration in position/velocity components. Qualified counts any qualified first contact by the horizon; timely also requires first contact by tick 2724. Timely is called Q in the original R02 files. Empty failure label denotes completion. |
| `r02_scenario_effects.csv`, `r02_contrasts.csv`, `r02_gates.csv` | Scene means are fractions over both schedules. D compares 00 minus 11; P and V average the two backgrounds; J is 11−10−01+00. I subtracts nominal from slowdown. Suffixes 0 and 1 identify the other channel's background. Cohort means, confidence intervals and leave-one-out ranges ending in pp are percentage points. Blank intervals identify contrasts for which the original program did not compute an interval. The gate indicator is binary. |
| `r02_prefixes.csv` | One representative of eight identical saved prefixes. Boundary is a physics tick. Counts are comparison calls or PID updates. Maximum discrepancies are native filter diagnostic units, acceleration/status and RPM respectively. Hashes of matched inputs and reconstructed internals are separate. |
| `r03_events.csv`, `r03_arm_endpoints.csv` | 480 existing CV/CA trajectories, plus summaries before/after matching. Y is completion, Q is qualified first contact by the mission cutoff, L is late qualified first contact and R_other is other timely qualified noncompletion. Their original R03 names are Y, Z, E and U. Tick columns refer to contact, zero command, first state in a completed support span and completion. Absent events are empty. |
| `r03_margins.csv`, `r03_matches.csv` | For each scenario/schedule, tD, tB, T_ref, M and ref_segment_end_tick are integer physics ticks (original field names). z_after is metres, updates is the number of 12 Hz reference updates. Eligible_edges and selection are at the scenario level. Each matched scenario appears once per cohort; the EE and LL distances in ticks are retained separately. |
| `c3_node_windows.csv` | One complete C3 window for one source flight, issue tick and evaluation operator. node_1–node_12 are the controller-weighted sums of squared horizontal position and velocity errors at 20-tick steps. weighted_mean doubles the last node and divides by 13. The underlying errors are in m and m/s. These are reference-error scores. |

For event-duration quartiles, `recovery_s` includes all recovery occupancies from launch to first contact or cutoff. Qualification and completion times condition on the corresponding observed event. Comparing medians from different contact subsets gives a descriptive difference.

