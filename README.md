# Princeton Zoning Check

**The Zoning Gap: Screening Residential Zoning Conformance in Princeton, NJ.** CEE 420 Urban AI, Princeton University, Fall 2026. Author: Stephanie Ma.

This repository holds two things:

1. **The public website**, served by GitHub Pages from the root of `main`: <https://symym.github.io/Princeton-Zoning-Check/>. A resident looks up one address and sees how that home measures against its district's lot, yard, floor-area, coverage and height rules, plus a neighborhood hexagon map.
2. **The reproducibility package** in `analysis/`: every script, the rules table, a frozen snapshot of the inputs, and the expected results. One command rebuilds every number in the report and poster, and the website's data files, from raw inputs.

The results are a screening estimate, not a legal zoning determination. Only the Princeton Zoning Officer can decide whether a home conforms.

## Quick start (what a grader runs)

Needs Python 3.11 or newer (tested with 3.13) and, optionally, Node.js 18+ for two JavaScript checks. About 2 minutes on a laptop, with no network after the install.

```bash
git clone https://github.com/symym/Princeton-Zoning-Check.git
cd Princeton-Zoning-Check
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate (then run the steps in run_all.sh by hand, or use Git Bash)
pip install -r requirements.txt                       # or: conda env create -f environment.yml && conda activate princeton-zoning
./run_all.sh
```

`run_all.sh` unpacks the input snapshot, runs every step in order, and finishes with `scripts/14_check_outputs.py`, which compares the results with `analysis/expected/`. A successful run ends with:

```
PASS building_may_conflict: 1163
...
All checks passed.
```

The run also regenerates the website's `data/*.js` files. On a fresh clone on 2026-11-28 they came out byte for byte identical, so `git status` showed no changes. On other machines (for example the GitHub Actions runner), every status is identical, but about 35 drawn buildable-area shapes and the measured width and depth of 2 near-square lots (under 1%) come out slightly different. The polygon operations leave different tiny slivers depending on the CPU and GEOS build, so `git status` may list `data/parcels.js` and `data/zones.js` as changed. `python analysis/scripts/15_compare_site_data.py <committed copy> data/parcels.js` checks this. It fails on any status or attribute difference, or on a measurement off by more than 1%, and reports smaller drift. The GitHub Actions check runs this comparison.

To rebuild from the live sources instead of the snapshot, run `./run_all.sh --fetch` (needs internet and `pdftotext` from poppler). The town's GIS layers and the Zoning Board agenda list change over time, so a live run can drift from the reported numbers; the check at the end shows by how much.

## Expected results

From `analysis/expected/headline.json` and the tables beside it:

| Result | Value |
|---|---|
| House lots screened (one- and two-family, incl. 84 tax-exempt-owned houses) | 6,344 |
| Lots in districts whose rules are in the table | 5,389 |
| **Building standards: may conflict** | **1,163 (22%)** |
| Building standards: verify / meets | 2,177 / 2,038 (11 not checked) |
| Lot standards (area, width, depth, frontage): may conflict | 2,225 (41%) |
| Most frequent building conflicts | min. side yard 673, combined side yards 383, FAR 311, rear 102, front 27 |
| Share with a building conflict, former Borough vs former Township | 35% vs 16% |
| Zoning Board cases, 2020–2026 (agendas) | 184, of which 133 matched to a parcel |
| Variance-tag validation, 38 hand-labelled cases | micro precision 0.94, recall 0.89 (27/38 exactly right) |
| What-if engine (`app/scenario.js`) vs Python | 99.2% of 5,389 homes identical (45 boundary ties) |
| Poster: R-6 side yard 15 ft → 11 ft | any building flag 29% → 13% (`poster/out/r6_sweep.json`) |
| Poster: hexagon size 15–100 acres vs 38 acres | rank correlation 0.82–0.86 |

**About the validation labels.** The 38 gold labels in `analysis/data/interim/zba_validation_gold.csv` were made by the same author who wrote the keyword rules, so the precision and recall above are likely optimistic. An independent spot-check of the labels is in progress. `scripts/10b_llm_extract_zba.py` (Claude API, needs `ANTHROPIC_API_KEY`) gives a second, independent tagger to score on the same sample; it was not run for the reported results.

## Repository layout

```
index.html, about.html, scenario.js, data/*.js, .nojekyll   public website (GitHub Pages root). Built by step 13; do not edit by hand.
run_all.sh                     runs the whole analysis
requirements.txt, environment.yml
LICENSE                        MIT for code; data terms in DATA_SOURCES.md
DATA_SOURCES.md                every input, with citation, date, license
analysis/
  METHODS.md                   detailed methods and build log for each step
  scripts/                     numbered pipeline steps (below)
  app/                         website source: index.html (public view), about.html, scenario.js, test_scenario.js
  data/raw_snapshot_2026-11-28.zip   frozen inputs (10 MB); unpacked to data/raw/ by run_all.sh
  data/rules/                  rules table transcribed from the Princeton code (rebuilt by step 04)
  data/interim/                zba_case_blocks.csv (Board agenda items, names removed), zba_validation_gold.csv (38 labels)
  data/processed/              outputs (git-ignored; created by the run)
  expected/                    reference results for the check
  poster/                      scripts behind the poster's figures and sensitivity numbers
```

## Run order

`run_all.sh` runs these in order (all from `analysis/`). Times are for a laptop.

| Step | Script | Reads | Writes |
|---|---|---|---|
| fetch* | `02_fetch_princeton_gis.py` | Princeton GIS (ArcGIS Online) | `data/raw/` parcels, CAMA buildings, zoning, overlays, clusters, boundary |
| fetch* | `03_fetch_footprints.py` | Microsoft building footprints | `data/raw/ms_building_footprints.geojson` |
| fetch* | `03b_fetch_more_footprints.py` | Overture Maps (S3), FEMA USA Structures | `data/raw/overture_buildings.geojson`, `usa_structures.geojson` |
| fetch* | `08_fetch_zba.py` | Princeton Agenda Center | `data/raw/zba/*.pdf`, `manifest.csv` |
| fetch* | `08b_zba_pdf_to_text.py` | the PDFs | `data/interim/zba_text/` |
| fetch* | `09_segment_zba.py` | agenda text | `data/interim/zba_case_blocks.csv` |
| 04 | `04_build_rules_table.py` | values transcribed from the code | `data/rules/*.csv` |
| 04b | `04b_pick_footprints.py` (25 s) | raw outlines, parcels | `data/processed/house_outlines.geojson` |
| 05 | `05_screen_parcels.py` (40 s) | rules, parcels, zoning, outlines | `screening_parcels.*`, `summary_by_district.csv`, `summary_by_rule.csv`, `buildable_envelopes.geojson` |
| 10 | `10_classify_zba.py` | case blocks, screening | `zba_cases.csv`, `zba_issue_summary.csv`, `zba_vs_screening.csv` |
| 11 | `11_validate_zba.py` | gold labels, case tags | `zba_validation.csv` |
| 12 | `12_zba_summary.py` | cases, screening | `zba_by_district.csv`, `zba_vs_screening_rates.csv`, `zba_issues.png` |
| 07 | `07_build_app_data.py` | processed outputs | `app/data/*.js` |
| 13 | `13_build_site.py` | app source + data | public site files at the repo root; `app/planner.html` (local only) |
| check | `node app/test_scenario.js`, `node poster/sweep.js`, `python poster/hexsens.py` | app data | what-if engine check, poster numbers |
| check | `14_check_outputs.py` | processed outputs | PASS/FAIL against `expected/` |
| check | `15_compare_site_data.py` (CI) | committed and rebuilt `data/*.js` | results identical; map-shape drift reported |

\* Only with `--fetch`. The default run uses the snapshot and the committed case blocks instead.

Optional, not run by `run_all.sh`: `01_fetch_parcels.py` (NJGIN statewide parcels, a cross-check no step reads), `06_qc_plots.py` and `06b_qc_outlines.py` (QC pictures), `poster/figs.py` and `poster/fig_sens.py` (poster images; need `qrcode` and look best with the Carlito font), `10b_llm_extract_zba.py` (needs an API key).

## Privacy

The project's rule is that individual homes are never publicly labelled as nonconforming.

- **Not committed:** the per-lot result tables (`screening_parcels.*`), the case-to-parcel table (`zba_cases.csv`), and the planner view (`app/planner.html`), which colours every lot by its result. All are git-ignored and exist only after a local run. The committed expected results are counts by district and rule.
- **Inputs:** owner names, mailing addresses, deed references, sale prices, assessed values and tax amounts are dropped when the data is fetched (`02_fetch_princeton_gis.py`) and are not in the snapshot.
- **Zoning Board text:** lines naming owners, applicants and attorneys are removed in step 09. The source PDFs (which do name people) are not redistributed; `--fetch` downloads them from the town.
- **The public site** ships `data/parcels.js` with each screened lot's result, because an address lookup needs it. The page shows one lot at a time and never colours the map home by home, but the file itself is readable by anyone technical. This is a known trade-off, discussed in the report.

## Known gaps

- 955 house lots are in districts whose rules are not in the table yet (R-M, R-H, R-T, R-1/AH, CB and others). They are shown on the site as "not checked".
- Not checked yet: the height-to-setback ratio, the Township garage and façade standards, accessory structures, and the mean prevailing front setback (front yards go to "verify"). The Board cases show the first two are common requests.
- FAR uses assessor living area as a stand-in for gross floor area.
- The ZBA minutes for 2017–2020 are downloaded but not used; extracting cases from narrative minutes is the job of the optional LLM script.

## License and citation

Code: MIT (see `LICENSE`). Data: see `DATA_SOURCES.md`. The house outlines in the website data and the snapshot are derived in part from OpenStreetMap (© OpenStreetMap contributors) and Microsoft building footprints, both under the Open Database License (ODbL 1.0), so those derived files are shared under ODbL as well.

Cite as: Ma, S. (2026). *The Zoning Gap: Screening Residential Zoning Conformance in Princeton, NJ.* CEE 420 Urban AI course project, Princeton University. https://github.com/symym/Princeton-Zoning-Check

Much of the code was written with help from an AI assistant (Claude); the report's appendix describes how it was used and checked.
