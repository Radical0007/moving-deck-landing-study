# Moving-deck landing experiments

This bundle accompanies *Forecast Accuracy and Landing Completion on a Moving Deck under Intermittent Observations*. It contains the data needed to recalculate mission outcomes, paired effects, figures and manuscript tables. The two separate raw archives contain every historical and new flight. No public repository or archive identifier has been assigned.

## Install

The reference run used CPython 3.11.18 x64 on Windows, NumPy 1.26.3, SciPy 1.14.1 and the bundled PyBullet 3.2.5 binary. The CF2X and DSLPID assets are from gym-pybullet-drones commit 781e4340fd1a83d643ae8f874b9ec0172d0a99d3. The historical reproduction checkout was f7610b437413b5500b2d18c6640aa81612e1a8eb. The new extension is versioned by its SHA-256 seal. The environment for numerical analysis has no machine-specific dependency paths. Exact native flight replay needs the included Windows x64 extension for Python 3.11 and an ASCII-only directory for staged URDF assets.

~~~powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\Activate.ps1
python tests/verify_package.py
~~~

## From the archived scores to the paper

Run these commands from the directory containing this README. The scripts use paths relative to their own source. The statistical CSVs are plain UTF-8. Running analytical and plotting commands rewrites their derived output files.

~~~powershell
python -m landing_repro metrics
python scripts/audit_history.py
python scripts/summarize_extension.py
python scripts/manuscript_tables.py
python scripts/generate_figures.py
python scripts/extension_figures.py
python scripts/make_supplement.py --out results/supporting
~~~

The three English and three Chinese TeX table fragments are written to results/manuscript_tables/tables. The 600 dpi RGB PNGs, SVGs and vector PDFs appear in figures. Original filenames are stable. In reading order, the six main figures use filename prefixes fig1, fig2, fig3, fig6 (sensitivity), fig4 (diagnostic) and fig5 (two S-04 traces). Figure S1 shows the control signal and gate. For the additional supporting PDF, run pdflatex on Supplement.tex in results/supporting.

## From raw flights

Extract Historical_Raw.zip and New_Experiment_Raw.zip into separate directories. For example, use sibling directories named historical_raw and new_raw. Preserve the subdirectories encoded in each archive.

~~~powershell
python -m landing_repro verify --archive-root ../historical_raw
python scripts/historical_mechanism.py ../historical_raw
python scripts/collect_extension.py ../new_raw
python scripts/audit_history.py
python scripts/summarize_extension.py
~~~

The first command checks all 1,144 historical trajectory hashes and geometry-based scores. The new collector independently checks all 1,280 flights, all 320 four-arm prefixes and the masks for eligible forecast landmarks. File-level SHA-256 inventories are in manifest and in each raw ZIP. Re-run the table and figure commands after extraction. Without the full raw archives, the provided trial/forecast/event tables and the ten historical example trajectories suffice for all main figures and effect estimates.

## Repeat the native simulation

The immutable assignments and inference procedure are in protocols/extension/plan.json and seal.json. The run command checks the seal before launching a world. Use a new run directory to replay trajectories. The assets directory is the small ASCII-only staging directory for the Bullet loader. The launcher's individual-flight completion checks allow interrupted runs to resume with the same plan.

~~~powershell
python -m landing_repro simulate --round R111 --case R111_111204_LL_LK --assets D:\DronesAssets --out ../replay_s04
python -m extension.run --assets D:\DronesAssets --out ../repeated_extension --workers 6
python scripts/collect_extension.py ../repeated_extension
python scripts/summarize_extension.py
~~~

CPU and execution times in JSON vary by machine. Compare the saved trajectories, scores and paired statistics for scientific equivalence. The geometry/contact constraints remain fixed in all genuine sensitivity runs. The old review_checks script contains historical offline diagnostics only.

## Records and rights

The 118 historical scenario identities and 40 new identities are disjoint. The first 20 new identities also serve as the sensitivity sample. D reuses the deployable C2 arms. The 2,424 flights therefore represent 158 scenario identities, including all historical, diagnostic and new arms. Frozen historical decisions are under data/archived/R*/ and their design records under protocols/historical. The historical package also contains the original three plate-rendering sources and their references for the independent historical verification command. DATA_DICTIONARY.md describes the new statistical files and native fields. Third-party notices, binary sources and exact-copy hashes are in provenance and vendor. Release and citation metadata await author confirmation.
