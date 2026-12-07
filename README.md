# Moving-deck landing under intermittent observations

I’m Yi Jiang, the first author of *Forecast Accuracy, Reference-Channel Sensitivity, and Endpoint Divergence in Moving-Deck Quadrotor Landing under Intermittent Observations*. I co-authored this study with Boling Wang and Yanan Luo and maintain this repository so readers can inspect and reproduce our results. Boling Wang is the corresponding author. [Contact Boling Wang](mailto:wbling@ncist.edu.cn)

[Supplement (PDF)](Supplement/Supplement.pdf) · [Guide to figures and tables](figures/README.md) · [Raw trajectories](https://github.com/Radical0007/moving-deck-landing-study/releases/tag/data-v1) · [Citation](CITATION.cff)

## Read the results

The study follows **2,744 simulated flights across 178 independent scenarios**. In the slowdown condition of the reference-channel experiment (E3), constant-velocity preview produced more qualified first contacts than constant-acceleration preview (28 vs. 25 of 40), but fewer flights completed the required period of support (17 vs. 21). [Figure 4](figures/fig4_channel_and_endpoint.png) · [Counts by arm](Supplement/data/r03_arm_endpoints.csv)

The [flight index](Supplement/data/all_flights.csv) has one row per flight. Use `case_id` to join a flight to its outcomes and `scenario` to identify paired observations. The [data dictionary](Supplement/DATA_DICTIONARY.md) maps studies E1–E5 to the archive identifiers and defines the fields. The [catalog](Supplement/data_catalog.json) gives the keys, row counts, sources and SHA-256 digests for all [49 CSV tables](Supplement/data).

## Redraw the figures

Use PowerShell in the repository root. The commands write into the checkout. The reference environment is Windows x64 with CPython 3.11.18. With 64-bit Python 3.11 on PATH, create the environment once for both redrawing and reanalysis.

```powershell
python -m venv .venv
$studyPython = '.\.venv\Scripts\python.exe'
& $studyPython -m pip install -r .\Reproducibility\baseline\requirements.txt
& $studyPython .\Reproducibility\reproduce.py --stage figures
```

The command reads the supplied CSVs, archived measurements and small example traces. It writes Figures 1–7 to `figures/` and Figures S1–S3 to `Supplement/figures/` in PNG, SVG and PDF. A repository checkout contains all the inputs for this step.

## Recalculate from raw trajectories

Download the four ZIPs from [data-v1](https://github.com/Radical0007/moving-deck-landing-study/releases/tag/data-v1) into `Raw/`, beside the [checksum manifest](Raw/manifest.json). Keep them zipped. The four files total 2.39 GB (2,392,051,823 bytes).

| Archive | Flights | Coverage |
| --- | ---: | --- |
| `Historical_Raw.zip` | 1,144 | Historical experiments on 118 scenarios, including the command-aware diagnostic. |
| `New_Experiment_Raw.zip` | 1,280 | Validation on 40 scenarios and six sensitivity settings on a subset of 20. |
| `R02_Native_Flights.zip` | 320 | Reference-channel experiment on 20 additional scenarios. |
| `A_telemetry.zip` | 624 already counted | Auxiliary measurements for historical flights, keyed by `case_id`. |

With GitHub CLI and access to the release, download and verify all four files in PowerShell.

```powershell
gh release download data-v1 --repo Radical0007/moving-deck-landing-study --pattern "*.zip" --dir .\Raw --skip-existing
& $studyPython .\Reproducibility\reproduce.py --stage verify-raw --raw .\Raw
```

Full reanalysis uses Windows x64, CPython 3.11 and the packaged PyBullet 3.2.5 runtime. The native loader stages assets in a writable ASCII-only directory under `$env:PUBLIC`. Run the following in a fresh checkout with the environment set up above. If the ZIPs live elsewhere, pass their directory to `--raw`.

```powershell
& $studyPython .\Reproducibility\reproduce.py --stage analysis --raw .\Raw
git diff --exit-code -- Supplement/data Supplement/data_catalog.json
```

The analysis checks all four archive sizes and SHA-256 digests, verifies the 960 registered files for the 320 E3 flights, and rebuilds the supplementary tables from the trajectories and frozen inputs. The Git command exits with status 0 when the tables and catalog match the distributed versions.

To rebuild the [supplement](Supplement/Supplement.tex), run `--stage typeset` with pdfLaTeX on PATH, or add `--tex-bin` followed by the directory containing the executable. `--stage all` runs the analysis, redraws all ten figures and typesets the supplement.

## Experimental record

The [baseline package](Reproducibility/baseline) preserves the historical and extension experiments and their original documentation, which covers 2,424 flights. The [follow-up protocol](Reproducibility/evidence/followup/protocol.json), [failed diagnostic](Reproducibility/evidence/followup/LF-R02-E01/incident.md) and [channel audit](Reproducibility/evidence/followup/channel-audit/report.md) document the later experiments. The original Chinese reports include paths from the study workstation. Use the [raw-trajectory instructions](#recalculate-from-raw-trajectories) to rerun the analysis. To check the registered follow-up inputs from the repository root, run `& $studyPython .\Reproducibility\reproduce.py --stage sources`.

## License

I release the original reproduction code under the MIT License and the original research data under Creative Commons Attribution 4.0 International. The data license covers the supplementary CSV tables and all four `data-v1` trajectory archives. [MIT License](LICENSE) · [Data license and attribution](LICENSE-DATA.md)

These terms cover the original study code and data supplied in the historical baseline. The packaged baseline notice records the terms at the time of that review. Third-party components retain their original licenses. [Third-party sources and licenses](Reproducibility/baseline/provenance/SOURCES_AND_LICENSES.md)
