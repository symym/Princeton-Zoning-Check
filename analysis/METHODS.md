# Methods and build log

This is the detailed record of each step, written as the project was built (2026-11-25 to 2026-11-28). Paths are relative to `analysis/`. For how to run everything, see the [README](../README.md); `../run_all.sh` runs the steps in the right order (the ZBA steps 08 to 12 run before step 07, because 07 reads the case table).

# Steps 1–2: data inventory

## Rules (step 1): `data/rules/`

| File | What it is |
|---|---|
| `residential_bulk_rules.csv` | 19 rows: one per residential district × dwelling type. Min lot area/width/depth/frontage, front/side/combined/rear setbacks, max height/stories, max FAR, coverage, height-to-setback ratio, code section, source URL, caveats. |
| `impervious_coverage_township.csv` | Former Township sliding scale for max impervious coverage by lot size (T10B-246.1). |
| `cross_cutting_rules.csv` | Rules that change the table result: proportional FAR on undersized lots, narrow-lot setback relief, porch/eave projections, A/C units, mean prevailing front setback, accessory structures. |

**Sources** (Princeton code on ecode360, legislation through 2026-10-12):
- Former Borough: Chapter B17A, Land Use and Zoning ([ecode360.com/36813655](https://ecode360.com/36813655)), §§ B17A-232, -240, -246, -258, -265, -266, -268.26, -373, -376, -376.1, -403
- Former Township: Chapter T10B, Land Use ([ecode360.com/36739376](https://ecode360.com/36739376)), § T10B-246 Schedule of Regulations ([PDF](https://ecode360.com/attachment/340118/PR4086-T10Bc-Schedule%20of%20Regulations.pdf)), §§ T10B-246.1, -251, -252.1, -255.2, -256.2, -330

Districts covered: Borough R1, R2, R3, R4, R4A (single-family; two-family for R3/R4/R4A), plus Township R-1 to R-9, R-A, R-B (single-family).

## Spatial data (step 2): `data/raw/`

| File | Source | Rows | Notes |
|---|---|---|---|
| `zoning_districts_2026.geojson` | Princeton GIS, "Zoning_Authoritative" layer (last edited Oct 2026) | 67 | Zone codes carry a **B/T suffix** (e.g. `R-1 B` vs `R-1 T`). That suffix is essential, because Borough R1 and Township R-1 have very different rules. |
| `zoning_districts_with_links.geojson` | Princeton GIS | 56 | Older version with a link per zone to its ecode360 section |
| `zoning_overlays.geojson` | Princeton GIS | 21 | Affordable housing overlays (AHO-x), RSC-2, G-1, R-HF-W subzones |
| `cluster_developments.geojson` | Princeton GIS | 13 | Residential cluster subdivisions, which follow their own lot standards (T10B-192) |
| `parcels_2025.geojson` | Princeton GIS, 2025 parcels + tax records | 8,875 | property class, assessor zoning, land dimension, acreage, units. **Owner fields removed.** |
| `cama_buildings.geojson` | Princeton GIS, PowerCAMA | 8,869 | building SF, year built, story height, design, roof. This gives a FAR estimate without imagery. |
| `princeton_parcels_modiv.geojson` | NJGIN statewide Parcels + MOD-IV composite | 8,839 | Backup/cross-check. Owner fields removed. |
| `ms_building_footprints.geojson` | Microsoft Global ML Building Footprints, Feb 2026 release | 8,033 | Clipped to the municipal boundary. Includes a model height estimate (m). |
| `overture_buildings.geojson` | Overture Maps buildings, release 2026-11-18.0 | 8,468 | 7,966 OpenStreetMap outlines (mostly hand-traced) and 502 Microsoft. Fetched by `03b_fetch_more_footprints.py`. |
| `usa_structures.geojson` | FEMA / ORNL USA Structures | 7,551 | Outlines traced from imagery, with occupancy class and height. Fetched by `03b_fetch_more_footprints.py`. |
| `municipal_boundary.geojson` | Princeton GIS | 1 | |
| `township_schedule_of_regulations.pdf`, `consolidated_zoning_map.pdf` | ecode360 attachments | | Originals, kept for reference. The map PDF is a low-resolution scan, so use the GIS layer instead. |

## First look (aggregate only)

- 7,159 class-2 (residential) parcels. 5,970 (83%) fall in a district the rules table covers.
- Uncovered residential parcels are mostly in R-M (298), R-H/12 (208), CB (152, mostly condos), R-1/AH (144), and R-T (109). These districts use cluster or affordable-housing rules located in other sections.
- On a lot-area-only check, about 48% of covered parcels are smaller than their district minimum. This is the expected pattern of older lots under later zoning. Cluster subdivisions likely inflate the share in Township R-2 and R-A, so they need their own handling.
- 5,831 of 7,159 residential parcels contain at least one Microsoft footprint. The rest are mostly condo/common lots, plus some footprint gaps.

## Known gaps and caveats

1. **Height-to-setback ratio notation differs.** Borough writes "1.5:1" (height : setback, max). The Township schedule writes "1:1.5", and T10B-251 calls it vertical:horizontal. Both are stored raw. I'll confirm the Township reading before computing it.
2. **No coverage limit for Borough single-family.** The Borough uses FAR only, while the Township uses FAR plus impervious coverage.
3. **FAR needs gross floor area.** CAMA "building SF" is the closest proxy, but it may leave out basements/garages the way the code does or doesn't. Treat FAR results as "verify".
4. **Mean prevailing front setback** (B17A-376.1 / T10B-252.1) means the required front setback depends on the neighbours. Version 1 will use the district minimum and flag these cases.
5. **Not yet in the table:** R-M, R-H, R-T, R-1/AH, R-2/AH, cluster lot standards (T10B-192), and the AH and overlay districts.
6. **Building outlines** come from three sources (OpenStreetMap through Overture Maps, FEMA USA Structures, Microsoft). Step 3a picks the best one for each house; see below.
7. **Code text:** ecode360 blocks scripts (Cloudflare), so the code was read through a browser, and only the residential sections were transcribed.
8. **The zoning layer is named "2026_Zoning_Update_Draft_For_Review"**, but its layer is "Zoning_Authoritative", and its zones match the current code. It is the layer the town's public Zoning map uses.

---

# Step 3: screening computation (2026-11-27)

Run `scripts/03b_fetch_more_footprints.py` (downloads, about 1 min) and `scripts/04b_pick_footprints.py` (about 25 s) first, then `scripts/05_screen_parcels.py` (about 40 s). Run `scripts/06_qc_plots.py` for internal QC pictures.

## Step 3a: choosing the house outline (`04b_pick_footprints.py`)

The Microsoft outlines are machine-drawn: corners are often rounded or wobbly, some houses are missing, and attached houses come out as one blob. So every house lot now gets the best of three outlines:

- **OpenStreetMap** (via Overture Maps): mostly hand-traced, so the shapes are the most accurate. Preferred.
- **FEMA USA Structures**: traced from imagery. Second choice.
- **Microsoft ML footprints**: last resort.

For each lot and source, the principal building is the largest outline of at least 400 sq ft lying mostly on the lot. An outline with at least 30% and 300 sq ft of its area on neighbouring house lots is cut at the lot line (row and twin houses drawn as one building). An outline is "plausible" when its area × assessor stories is 0.55 to 2.2 times the assessor living area. The highest-priority plausible outline wins.

Each outline gets a confidence level. **High** means a second source agrees (overlap IoU ≥ 0.6). **Medium** means only one good source, or the outline was cut at the lot line. **Low** means an implausible size, under 70% on the lot, or sources that disagree (IoU < 0.35). Low-confidence outlines turn yard results into "verify".

Result for the 6,344 screened lots: 6,016 OpenStreetMap, 194 USA Structures and 82 Microsoft outlines. Confidence is high for 4,857, medium for 1,264 and low for 171. 771 were cut at a lot line, and 52 lots have no outline in any source. Compared with Microsoft-only outlines, 377 houses gained an outline and the building result changed for about 1,000 homes, mostly between "may conflict" and "verify". `qc_outlines.png` (from `06b_qc_outlines.py`) draws all sources for 12 lots.

On townhouse lots drawn around the house itself (outline cut at the lot line, lot under 4,000 sq ft), coverage is controlled for the whole development, so coverage results there are "verify".

## What it does

For each one- or two-family house lot (6,344 parcels), the script:

That is every tax class 2 (residential) parcel except condo units, plus 84 houses owned by tax-exempt organizations such as churches, schools and the University (tax class 15, kept only when the assessor describes a one- or two-family house, flagged `tax_exempt`). Zoning rules apply to these houses regardless of who owns them. Every other lot is shown in the app as an outline with the reason it isn't checked.

1. **Assigns a zone.** It places the parcel's interior point in the official zoning layer (Borough/Township suffix included). Split-zoned lots, with less than 90% of the area in one zone, are flagged. So are lots in cluster subdivisions.
2. **Measures the lot.** Area comes from the parcel polygon. Width and depth come from its minimum rotated rectangle, with width taken parallel to the street.
   - Street edges are found as lot lines within 4 ft of the street right-of-way. The right-of-way is land not covered by any parcel. Slivers under 16 ft wide are removed so parcel gaps aren't treated as streets.
   - Frontage is the street-edge length. Lots with 2+ street sides are marked corner/through lots.
3. **Matches buildings.** The principal building is the outline chosen in step 3a. Sheds and garages for coverage come from the Microsoft footprints that don't overlap it.
4. **Measures setbacks** from the principal building:
   - front: to the street edges
   - rear: to interior edges roughly parallel to the street, in the back half of the lot
   - sides: to the other interior edges, split left/right, giving the minimum side and the combined side yards
5. **Computes FAR** as assessor building SF / lot area. The allowed FAR includes the proportional-FAR bonus for undersized lots (B17A-373(b), T10B-330).
6. **Computes coverage** as footprint area / lot area. The Township compares it to the impervious sliding scale, but driveways aren't measured, so only clear exceedances are flagged. Borough R4A compares it to the 30% building coverage limit.
7. **Checks height** with the Microsoft height estimate and the stories in the assessor description. Both are noisy, so this check can only clear a building or send it to "verify".

## Status rules

| Status | Meaning |
|---|---|
| `meets` | Clears the rule by more than the tolerance |
| `may_conflict` | Falls short by more than the tolerance |
| `verify` | Within tolerance, or the data is unreliable |
| `not_checked` | No data, or the rule doesn't apply |

Tolerances: setbacks ±3 ft, lot area ±3%, width/depth/frontage ±5%, FAR ±10% of the allowed value.

A `may_conflict` is downgraded to `verify` when any of these apply:
- the lot is irregular
- it is a corner or through lot (setbacks)
- the footprint crosses the lot line by more than 5%, or a measured setback is under 1 ft (misregistration or party wall)
- a front setback is subject to the mean prevailing setback rule
- the lot is split-zoned or in a cluster subdivision

A parcel is never `meets` overall if its setbacks couldn't be measured.

Each parcel also gets two group statuses:
- `lot_status` covers lot area, width, depth and frontage. Existing houses on undersized lots may still be enlarged if everything else complies (B17A-403(k)(1)).
- `building_status` covers setbacks, FAR, coverage and height. This is what usually triggers a variance.

## Outputs (`data/processed/`)

| File | What it is |
|---|---|
| `screening_parcels.geojson` / `.csv` | Per-parcel measurements, each check's status, overall/lot/building status, and the list of conflicting rules. **Internal only**: the public map should show aggregates. |
| `summary_by_district.csv` | Counts of overall, lot and building status by district |
| `summary_by_rule.csv` | Counts by district × rule × status |
| `qc_sample.png` | 12 random parcels drawn with neighbours and footprints, for eyeballing |

## Headline numbers (5,389 parcels in districts with rules)

- **Lot issues:** 2,225 (41%) may conflict, mostly lot area (1,786) and lot width (1,172).
- **Building issues:** 1,163 (22%) may conflict. 2,177 (40%) need verification, and 2,038 (38%) meet everything measured.
- **Most frequent building conflicts:** minimum side yard (673), combined side yards (383), FAR (311), rear (102), front (27). No coverage conflicts remain once townhouse lots are set aside.
- **Borough vs Township:** 35% of former-Borough parcels have a building conflict, compared with 16% of Township parcels.
- **By district:** Borough R4 is highest (55%), then Township R-9 (38%), Borough R3 (33%) and Township R-8 (32%). Township R-1, R-B and R-4 are lowest (3 to 5%).
- **Township R-6** requires 15 ft side yards on 85 ft-wide lots. The median measured minimum side yard there is 14.3 ft.
- **By year built:** 37% of pre-1940 houses have a building conflict, against 13% of houses built in 2000 or later.

## Known limitations

- Footprints come from aerial ML, so the edges are approximate. The ±3 ft tolerance absorbs most of the error.
- Rear/side classification is geometric. Irregular lots, flag lots and corner lots are sent to "verify".
- FAR uses assessor living area. The code's gross floor area may include or exclude attics, basements and garages differently.
- The height-to-setback ratio, accessory structures, and the mean prevailing front setback calculation are not checked yet.
- 946 residential parcels are in districts without rules yet (R-M, R-H, R-T, R-1/AH, CB and others).

---

# Step 4: map + pre-check web app (2026-11-27)

Rebuild the app data with `scripts/07_build_app_data.py`. To use the app, open `app/index.html` in a browser by double-clicking it. There is no server, but it needs internet for the map library (Leaflet) and the basemap.

**Check a property tab** (resident version, updated 2026-11-27)
- Search tolerates abbreviations and partial input ("35 rosedale rd"), with arrow-key suggestions. A lot can also be opened by link: `index.html#35%20ROSEDALE%20ROAD`.
- A plain-language verdict leads the result: "appears to conform", "parts may not meet today's rules" (with the reason that older homes are usually legally nonconforming), or "needs a closer look". Each rule is one sentence ("House to nearest side lot line: about 7.1 ft; the rule asks for at least 15 ft") with a tap-to-expand explanation.
- **What could be built here:** remaining floor area under the FAR limit (with a bar), the buildable area drawn on the map (lot minus front/side/rear yards, from `05_screen_parcels.py` → `buildable_envelopes.geojson`), the coverage limit in square feet, the height limit and yards. The house outline is drawn too. The envelope does not yet apply combined side yards, the height-to-setback ratio, mean prevailing front setback, or projections.

Earlier version:
- Type or pick an address, or zoom in and click a lot. Lot outlines appear from zoom 16.
- The panel shows the district, a lot status and a building status, and a table of each rule with its required value, the measured estimate and the status.
- It then lists notes explaining why something is "verify" (mean prevailing setback, corner lot, irregular shape, cluster subdivision, footprint offset), plus the relief provisions that may apply: nonconforming lots, proportional FAR, narrow-lot side-wall extension, and the 4.5:1 ratio on narrow lots.
- It links to the code section.

**Neighborhood map tab**
- A hexagon map (about 38 acres per cell) shows the share of screened homes where any building rule, the lot size, the side yard, combined side yards, FAR or the rear yard may conflict.
- Cells with fewer than 10 screened homes are hidden.
- Hovering or tapping a cell shows all its shares. The panel also shows town-wide totals.

**Privacy design**
- Lot colouring by building result (zoom 16+) is in the planner view only (`app/planner.html`); the public view never colours homes. See Step 7.
- The hexagon map never colors individual lots. Results for a lot appear only when someone looks that lot up.
- `app/data/parcels.js` contains per-lot results (no owner names). It ships with the public site because a lookup needs it; see Step 7 for how the public view limits what it shows.

Files:
- `app/index.html`
- `app/data/parcels.js` (7 MB)
- `app/data/hexes.js`
- `app/data/rules.js`
- `app/data/zones.js`

---

# Step 5: Zoning Board variance analysis (2026-11-27)

Run in order: `08_fetch_zba.py` (download), `09_segment_zba.py` (split agendas into case items), `10_classify_zba.py` (tag, dedupe, match, compare), `11_validate_zba.py` (accuracy), `12_zba_summary.py` (tables + figure). Optional: `10b_llm_extract_zba.py` (Claude API, needs `ANTHROPIC_API_KEY`).

## Data

- Princeton Agenda Center, Zoning Board of Adjustment: 154 meetings, 215 PDFs (2017–2026) in `data/raw/zba/`, with `manifest.csv`.
- Agendas from 2020 on list each case with a formulaic description, file number (e.g. Z24-450), block/lot, zone, and, in the Resolutions section, the outcome. Agendas from 2017–2019 are near-empty scans.
- Minutes exist for 2017–2020 (about 130k words of narrative). They are not yet used, because pulling cases out of free narrative is the job for the LLM script (`10b ... minutes`).
- Owner, applicant and attorney names are stripped during segmentation. No names are stored.

## Method

1. **Segment** (09): numbered agenda items that mention a Block become case blocks (418 blocks).
2. **Tag** (10): keyword rules on the agenda wording assign variance issues: side, combined side, rear, front, FAR (d(4)), height-to-setback ratio, coverage, height, lot area, lot width/frontage, neighbourhood design standards (front-facing garage setback, façade/side-wall length, motor courts), use (d variances), ADU, accessory structures, site plan, appeal.
3. **Dedupe**: blocks with the same file number become one case (184 cases). Processing time = first hearing on the agenda to the meeting where the resolution was memorialised.
4. **Match**: to screened parcels by block/lot, then by address (133 of 184 matched; zone on the agenda agrees with the GIS zone for 87% of matches that state one).
5. **LLM version** (10b): Claude (`claude-opus-5-5`) with a Pydantic schema returns the same tags plus project, outcome, vote and stated reasons, cached per case. Written and schema-checked, not run yet (needs an API key).

## Validation

38 randomly drawn cases were labelled by hand (`data/interim/zba_validation_gold.csv`; scored by `11_validate_zba.py`).
Rule-based tags: **micro precision 0.94, recall 0.89**, all tags exactly right on 27/38 cases. Weakest: neighbourhood design standards (recall 0.50) and height (0/1). Caveat: the same person wrote the rules and the labels, so this is optimistic. Running the LLM script and scoring it on the same sample gives an independent comparison.

## Findings (2020–2026, 184 cases; 142 residential)

- **Almost everything is approved.** 144 approved with conditions, 3 denied (a rear deck, an FAR/ADU conversion, rooftop solar panels 2 inches over the height limit), 29 not yet resolved in the data. Median time from first hearing to resolution: **35 days**.
- **Most requested relief (share of residential cases):** side yard 23%, lot area 23%, front yard 19%, height-to-setback ratio 18%, lot width/frontage 17%, FAR 16%, garage/façade design standards 13%. Accessory items (decks, garages, generators, parking) appear in about 37% of all cases. New homes on undersized lots are a distinct, recurring case type (lot area + width/frontage together).
- **Where:** cases per 1,000 screened homes are highest in Township R-9 (58), Borough R4 (47), Borough R1 (35) and Township R-8 (32). Across districts this rate tracks the screening's building-conflict share (Spearman 0.70, up from 0.50 with the Microsoft-only outlines).
- **Screening vs. cases** (`zba_vs_screening.csv`, 96 residential bulk cases on screened parcels):
  - FAR: the screening flags FAR on 7 of 22 parcels whose case asked for FAR relief, against 2 of 74 parcels whose case did not. That is a strong signal.
  - Lot area: 17/22 (77%) vs 40/74 (54%).
  - Side yard: 8/29 vs 9/67 flagged, but 17 of the 29 are "verify". Side yards are where the screening is most cautious (narrow, corner and irregular lots).
  - Front yard: never "may conflict", by design (the mean prevailing setback rule sends it to verify). The Board sees it in 19% of cases.
- **Gaps the cases reveal:** the height-to-setback ratio (18% of cases) and the Township garage/façade standards (13%) are common at the Board but not yet checked by the screening. They are the obvious next rules to add.

## Caveats

- Footprints are from February 2026, so a parcel's measured state may be before or after the work the case approved.
- Cases are what owners chose to apply for. Most conflicts flagged by the screening are existing conditions that never go to the Board.
- `zba_cases.csv` links public case addresses with screening results. Keep it internal like `screening_parcels`.

## Outputs (`data/processed/`)

| File | What it is |
|---|---|
| `zba_cases.csv` | One row per case: file no., address, block/lot, dates, outcome, days to resolution, issue tags, matched parcel and its screening checks |
| `zba_issue_summary.csv` | Cases, approvals, denials and median days by issue |
| `zba_vs_screening.csv` | For each rule, screening status of parcels whose case did / did not ask for that relief |
| `zba_vs_screening_rates.csv`, `zba_by_district.csv` | Share of cases vs share of homes flagged, and cases per 1,000 homes by district |
| `zba_validation.csv` | Per-tag precision/recall on the hand-labelled sample |
| `zba_issues.png` | Figure: what residents ask the Board for vs. what the screening flags |


---

# Step 6a: what-if tool for the municipality (2026-11-28)

The "Rule changes" tab in `app/index.html` lets a planner pick a residential district, change its rules (front, side, combined side and rear yards, floor area ratio, coverage, height, lot size and width) and see at once how many existing homes would conform.

- **Engine:** `app/scenario.js` re-runs the step 3 checks in the browser with the same margins and data-quality rules. `node app/test_scenario.js` re-checks all 5,389 homes with today's rules: 99.2% match the Python results exactly. The rest are ties at an exact tolerance boundary caused by rounding, and the tool compares against its own baseline, so they never show up as changes.
- **Edits:** sliders set the single-family rule. Two-family rows in the same district move by the same amount. In Township districts coverage is a sliding scale by lot size, so the tool shifts the whole scale up or down by a number of points.
- **Starting points:** four idea cards: "Match what's built" (each yard set to the size three in four homes in the district already have, never above today's rule), "A bit more floor area" (+10%), "Legalize typical lots" (lot size and width set to the district's median lot) and "Narrower side yards" (3 ft less, 6 ft less combined). "Reset to today's rules" undoes everything, and edited rules are marked with a bar on the left.
- **Reading the result:** a plain headline ("75 fewer homes in conflict") with stacked bars for today and with the changes. Each rule shows a small histogram of what is actually built in the district (green meets the setting, red falls short, dashed line = today's rule), the share of homes that already meet it, the number of Zoning Board cases from the district asking for relief from that rule (2020-2026, `app/data/zba.js`), and how many homes may conflict on that rule before and after.
- **Every district side by side:** a table of the share of homes that may conflict in each district today and under each idea, applied to that district alone.
- **Exports:** "Copy summary" puts a plain-text summary of the scenario on the clipboard for the policy brief, and "Download district table (CSV)" saves the comparison table.
- **Map:** hexagons show the net share of the district's homes whose result improves or worsens. Hexagons with fewer than 10 of the district's homes are hidden, so no single home can be picked out.
- **Example:** setting Township R-6 yards to what's built (side yard 15 ft to 11 ft) takes the share of R-6 homes with a possible building conflict from 29% to 13% (75 homes).

# Step 7: public and planner views, ready to publish (2026-11-28)

- **Public view** (`app/index.html`, `data-mode="public"`): "Look up a home" and "Neighborhoods" only. A visitor sees the result for the lot they search or click. The map is never coloured home by home, so nobody can browse which homes may conflict. Town-wide patterns stay in the hexagon map (at least 10 homes per hexagon).
- **Planner view** (`app/planner.html`, made by `scripts/13_build_site.py`): adds lot colours and the "Rule changes" tab, with a "Planner view" badge and a short note on who the tab is for. Not published.
- **Trust:** every page has a footer saying it is a screening estimate, not a legal zoning determination, with a link to `app/about.html` (sources, data dates, methods, privacy, how to report a problem).
- **Report a problem:** a link under every lot result. Set `REPORT_URL` in `index.html` (a GitHub "new issue" link gets the address pre-filled; any form link works). While it is empty the link goes to the About page.
- **Phone:** checked at 390 px wide: no sideways scrolling, no tap targets under 24 px, shorter search placeholder, smaller map legend.
- **Publishing:** `python scripts/13_build_site.py` copies only the public files (index, about, scenario.js, data/*.js, `.nojekyll`) to the repository root, which GitHub Pages serves from branch `main`, folder `/`. `app/planner.html` is git-ignored, so it is never published.
- **Privacy note:** the public site still ships `data/parcels.js` with every lot's result, because looking up any address needs it. Someone technical could read the file directly. The public view itself shows one lot at a time.
