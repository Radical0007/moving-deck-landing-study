# Data dictionary

## Units, ordering and missingness

Physical time is tick/240 seconds. A command issued at tick k produces state k+1. Position and standard deviation are metres, velocity m/s, acceleration m/s², rotor speed RPM, and angle degrees unless a native quaternion is specified. Rates are fractions in the CSV unless a field ends in _pp, which denotes percentage points. Empty cells are undefined or unavailable measurements, for example a contact time on a flight that never contacted the deck. Never substitute a zero for such a cell.

A base is the scenario identity. A schedule specifies the early/late choice for each observation blackout. The joint keys are round/base/schedule/arm for historical data and config/base/schedule/arm for the extension. Perturbing geometry, phase and noise at the scenario level generates the independent units. In C3 and sensitivity, N means nominal, L means post-descent phase transition, C and V mean CA and CV propagation. K is the historical command-aware diagnostic. B uses pre/post policies. The first 20 C3 identities also appear under the sensitivity reference. The Baseline rows in the trials file occur once per actual flight. The C3 and Baseline rows in aggregate files intentionally overlap.

## Scientific records

| File or group | Observation unit and interpretation |
|---|---|
| config/rosters.json | Historical identities, assignments and deterministic keyed seeds. Round identifiers map to A1 R88, A2 R91/R92, B0 R108, B1 R109, C1 R110, C2 and D R111. |
| protocols/extension/plan.json | Scenario list, raw independent streams, EE/LL assignments, 1,280 unique cases, fixed settings, primary and secondary endpoints. seal.json fingerprints source and numerical inputs. |
| data/archived/trace_manifest.json | One row per historical flight. Expected independent outcome, relative raw/metadata paths, original trajectory SHA-256 and size. |
| data/archived/figure* and guard_witnesses.json | Historical input contracts, per-scenario interactions/deletions, shadow losses, repair opportunities and native witness/tick extraction. |
| data/processed | Historical A2 matched-time identity forecast cells and B/C/D branch exposure inputs. |
| statistics/extension_trials.csv | Assigned flight, applied intervention, branch tick, independent success and exclusive failure, first contact, qualified contact time, contact slack, completion tick, longest stable span, separate severe-event flags, exits before/after branch, time above the position gate, horizontal position/speed tracking RMSE, solver counts and pre-branch digest. Contact slack is latest feasible minus first qualified contact time. No contact and late contact use all assigned flights as denominator. |
| statistics/extension_forecast_cells.csv | A single matched 0.50 s forecast landmark on an NC- or LC-sourced fit. Both candidate operators receive the same fit and true future target. Six possible offsets are 0, 20, 40, 60, 80 and 100 ticks from branch onset. Ineligible or missing slots are absent. extension_fixed_loss.csv records eligible scenarios/blocks/landmarks and scheduled slots. |
| statistics/extension_arms.csv | One cohort/setting and arm. Completion rate and its scenario-bootstrap limits, contact/exposure/safety counts, conditioned contact and slack means, update counts and post-branch descriptive measures. |
| statistics/extension_concordance.csv | Per setting and motion, CV gain, CV loss, both complete, both fail. Counts are paired schedule blocks. |
| statistics/extension_scenarios.csv | One identity per reported cohort/setting. delta_N and delta_L are average schedule differences. Delta is their difference. Data are fractions in this file. |
| statistics/extension_effects.csv and extension_inference.json | Scenario mean effect, percentile CI, positive/negative/tied counts, exact sign probabilities, leave-one-out extrema and full deletion vector. The JSON contains the paired sensitivity-minus-reference differences. |
| statistics/historical_paired_counts.csv and historical_audit.json | Original stratified concordance, scenario signs, frozen historical decisions, bootstrap and leave-out checks, exposure and forecast definitions. F-numbers in historical design gates refer to the corresponding protocol, and are separate from failure-category codes. |
| statistics/historical_F2_events.csv | One actual descent exit within an F2 flight. Mask bits 1, 2, 4 represent position margin, speed, observation age. Contains the recorded guard values, exit ordinal, first/last indicators and remaining time. |
| statistics/historical_F2_trials.csv and historical_F2_counts.csv | First, last and ever-observed masks at flight level, then disjoint event counts and nonexclusive flight counts by arm, round and motion. |
| statistics/historical_control_pairs.csv | Paired post-branch observations restricted to controller updates available in both arms. Signed forecast error means predicted minus realized longitudinal position at 0.50 s. Predicted endpoints must precede contact in both arms and the mission end. RMS command difference is computed within block before summarizing blocks. |
| statistics/historical_control_timeseries.csv | One actual controller update per selected flight. True deck/drone position, velocity and differenced acceleration; forecast position/velocity and node-6 acceleration; true future endpoint if available; tracking errors, margin, uncertainty, age, applied acceleration reference, four motor speeds, altitude, reference height, state, mask and solver status. |
| statistics/example_selection.csv | Additional examples from the median observed positive/tied scenario classes, after choosing a deterministic EE schedule. The three historical D witness comparisons are retained separately. |

## Compact trajectory arrays

Each .npz has a paired .json with simulation metadata, IDs, realized phase and initial offset, configuration, clocks and the recorded scorer output. The files use the original numerical arrays. In the shared state layout, states[0] is the initial state; states[:,0:3] and states[:,3:6] are vehicle position and velocity, [:,6:10] is the quaternion, [:,10:13] angular velocity, [:,13:16] deck position and [:,16:19] deck velocity. motor_rpm has four issued rotor commands for each transition between successive states.

outer[:,0] is physics tick, [:,10] position sigma, [:,11] age, [:,12] the estimated position margin, [:,13] estimated relative speed, [:,14:16] horizontal acceleration command, [:,16] reference altitude. The original flight/scoring code defines the full state and decline/recovery bit assignments. Outer rows stop when no further outer controller call is made. Full-state arrays and contact witnesses continue to the physical horizon. Forecast/measurement/bank arrays can contain missing values at disabled updates. Unreleased measurements and future commands are never made available to the legal predictor by analysis.

The compact contact witnesses in new flights distinguish top, side and ground contacts. Qualification uses the post-contact offset and tilt, the pre-contact velocity and the actual contact geometry. Stable support uses zero *issued* RPM and the reduced speed limit. Scoring consults all severe flags independently of the exclusive category. Full column definitions are executable in extension/storage.py, landing_repro/score_archive.py and scripts/collect_extension.py. Supplemental S1–S6 are one-factor settings, not populations.

## Originals and integrity

The two raw archives have separate manifest CSVs, which can also be found in manifest/. The new archive contains an NPZ, flight metadata JSON and independent result receipt for each case. Historical paths and names are kept unchanged for direct independent rescoring. Derived wall times and CPU-use metadata are run-specific. The frozen SHA inventory verifies original distributed files; a scientific replay can have the same states and scores while different wall-clock metadata produces different byte-level hashes.
