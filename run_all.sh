#!/usr/bin/env bash
# Run the whole analysis end to end, from raw inputs to the public site files.
#
#   ./run_all.sh            use the frozen input snapshot in analysis/data/raw_snapshot_2026-11-28.zip (default;
#                           reproduces the reported numbers exactly, no network needed after the environment is set up)
#   ./run_all.sh --fetch    download every input again from the live sources (needs internet; the town's GIS
#                           layers and the Zoning Board agendas change over time, so numbers can drift)
#
# Then it checks the results against analysis/expected/ (scripts/14_check_outputs.py).
set -euo pipefail
cd "$(dirname "$0")/analysis"
PY=${PYTHON:-python}
step() { echo; echo "=== $*"; }

if [[ "${1:-}" == "--fetch" ]]; then
  mkdir -p data/raw data/interim data/processed
  step "fetch Princeton GIS layers (parcels, CAMA, zoning, overlays, clusters, boundary)"; $PY scripts/02_fetch_princeton_gis.py
  step "fetch Microsoft building footprints";                    $PY scripts/03_fetch_footprints.py
  step "fetch Overture (OpenStreetMap) and FEMA USA Structures";  $PY scripts/03b_fetch_more_footprints.py
  step "fetch Zoning Board agendas and minutes (PDF)";           $PY scripts/08_fetch_zba.py
  step "convert Zoning Board PDFs to text";                      $PY scripts/08b_zba_pdf_to_text.py
  step "split agendas into case blocks";                         $PY scripts/09_segment_zba.py
else
  step "unpack the input snapshot (data/raw)"
  $PY -c "import zipfile; zipfile.ZipFile('data/raw_snapshot_2026-11-28.zip').extractall('.')"
  mkdir -p data/interim data/processed
  echo "using the committed Zoning Board case blocks: data/interim/zba_case_blocks.csv"
fi

step "04  rules table (transcribed from the Princeton code)";    $PY scripts/04_build_rules_table.py
step "04b pick one house outline per lot";                      $PY scripts/04b_pick_footprints.py
step "05  screen every house lot against its district rules";   $PY scripts/05_screen_parcels.py
step "10  tag Zoning Board cases and match them to parcels";    $PY scripts/10_classify_zba.py
step "11  score the tags against the 38 hand-labelled cases";   $PY scripts/11_validate_zba.py
step "12  Zoning Board summary tables and figure";              $PY scripts/12_zba_summary.py
step "07  package results for the web app";                     $PY scripts/07_build_app_data.py
step "13  planner view (local) + public site files at the repo root"; $PY scripts/13_build_site.py
if command -v node >/dev/null; then
  step "what-if engine (app/scenario.js) vs the Python results"; node app/test_scenario.js
  step "poster: R-6 side yard sweep";                           node poster/sweep.js
else
  echo "node not found: skipping app/test_scenario.js and poster/sweep.js"
fi
step "poster: hexagon size sensitivity";                         $PY poster/hexsens.py
step "check results against analysis/expected/";                 $PY scripts/14_check_outputs.py
