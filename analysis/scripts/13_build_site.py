"""Step 7: build the planner view and publish the public website files.

app/index.html is the public view (data-mode="public"): residents look up one lot at a time, the map is not
coloured home by home, and the Rule changes tab is left out. This script writes
  app/planner.html   the same page with data-mode="planner" (lot colours + Rule changes). Git-ignored: it is
                     never committed, so GitHub Pages never serves it. Open it locally.
  <repo root>/       index.html, about.html, scenario.js, data/*.js and .nojekyll: the public site that
                     GitHub Pages serves from the root of the main branch.
Run after 07_build_app_data.py. Only the files listed below are copied; nothing else at the root is touched.
"""
import pathlib, shutil
ROOT = pathlib.Path(__file__).resolve().parents[1]        # analysis/
SITE = ROOT.parent                                        # repository root = GitHub Pages root
APP = ROOT / "app"
src = (APP / "index.html").read_text()
assert 'data-mode="public"' in src
(APP / "planner.html").write_text(src.replace('data-mode="public"', 'data-mode="planner"', 1))
(SITE / "data").mkdir(exist_ok=True)
for f in ["index.html", "about.html", "scenario.js"]: shutil.copy(APP / f, SITE / f)
for f in ["rules.js", "zones.js", "hexes.js", "parcels.js", "zba.js"]: shutil.copy(APP / "data" / f, SITE / "data" / f)
(SITE / ".nojekyll").write_text("")
assert 'data-mode="public"' in (SITE / "index.html").read_text()
print("wrote analysis/app/planner.html (local only) and the public site files at the repository root")
