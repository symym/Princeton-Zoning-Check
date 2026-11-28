"""Build the residential dimensional-rules table for Princeton, NJ (one row per district x dwelling type).
Values transcribed from ecode360 (Municipality of Princeton code, legislation through 2026-10-12):
  Former Borough: Ch. B17A §§ B17A-232, -240, -246, -258, -265, -266, -268.26, -373, -376.1, -403
  Former Township: Ch. T10B § T10B-246 Schedule of Regulations (Attachment 3), -246.1, -251, -252.1, -255.2, -330
Blank = not regulated / not applicable for that district.  See data/rules/README.md for caveats."""
import csv, pathlib
OUT = pathlib.Path(__file__).resolve().parents[1] / "data/rules"
B_URL = "https://ecode360.com/36813655"   # Ch. B17A
T_URL = "https://ecode360.com/attachment/340118/PR4086-T10Bc-Schedule%20of%20Regulations.pdf"
COLS = ["gis_zone", "district", "former_muni", "dwelling_type", "min_lot_area_sqft", "min_lot_width_ft",
        "min_lot_depth_ft", "min_lot_frontage_ft", "min_front_yard_ft", "front_yard_mean_prevailing",
        "min_side_yard_ft", "min_combined_side_ft", "min_rear_yard_ft", "max_height_ft", "max_stories",
        "max_far_pct", "max_bldg_coverage_pct", "impervious_coverage_rule", "height_setback_ratio_raw",
        "code_section", "source_url", "notes"]
rows = []
def add(**k): rows.append({c: k.get(c, "") for c in COLS})

# ---- Former Borough, one-family (B17A-265 summary table; matches -232/-240/-246/-258) ----
bor = {  # dist: lot area, width, depth, front, comb side, min side, rear, FAR, HSR, section
 "R1": (20000, 125, 125, 35, 30, 10, 35, 25, "1.5:1", "B17A-232; B17A-265"),
 "R2": (10000, 75, 100, 30, 25, 10, 35, 30, "2.0:1", "B17A-240; B17A-265"),
 "R3": (7200, 60, 100, 25, 20, 8, 35, 40, "3.0:1", "B17A-246; B17A-265"),
 "R4": (6000, 60, 100, 25, 20, 8, 35, 40, "3.0:1", "B17A-258; B17A-265"),
}
for d, (a, w, dp, f, cs, s, r, far, hsr, sec) in bor.items():
    add(gis_zone=f"R-{d[1:]} B", district=d, former_muni="Borough", dwelling_type="single_family",
        min_lot_area_sqft=a, min_lot_width_ft=w, min_lot_depth_ft=dp, min_front_yard_ft=f,
        front_yard_mean_prevailing="yes (B17A-376.1)", min_side_yard_ft=s, min_combined_side_ft=cs,
        min_rear_yard_ft=r, max_height_ft=35, max_stories=3, max_far_pct=far,
        height_setback_ratio_raw=hsr + " (height:setback, max)", code_section=sec, source_url=B_URL,
        notes="No building/impervious coverage limit for 1-family in Borough R1-R4. B17A-403 design standards also apply.")
# R4A one-family (B17A-268.26) - coverage 30%
add(gis_zone="R-4A B", district="R4A", former_muni="Borough", dwelling_type="single_family", min_lot_area_sqft=6000,
    min_lot_width_ft=60, min_lot_depth_ft=100, min_front_yard_ft=25, min_side_yard_ft=8, min_combined_side_ft=20,
    min_rear_yard_ft=35, max_height_ft=35, max_stories=3, max_far_pct=40, max_bldg_coverage_pct=30,
    height_setback_ratio_raw="3.0:1 (height:setback, max)", code_section="B17A-268.26", source_url=B_URL,
    notes="35 ft buffer where R4A abuts R-3 (B17A-268.28).")
# Borough two-family (B17A-266; R4A from -268.26)
for d, a, f, far, cov, sec in [("R3", 5000, 25, 45, "", "B17A-266; B17A-246"), ("R4", 3300, 20, 45, "", "B17A-266; B17A-258"),
                               ("R4A", 3300, 20, 45, 30, "B17A-268.26")]:
    add(gis_zone=f"R-{d[1:]} B", district=d, former_muni="Borough", dwelling_type="two_family",
        min_lot_area_sqft=a, min_lot_width_ft=60, min_lot_depth_ft=100, min_front_yard_ft=f,
        front_yard_mean_prevailing="yes (B17A-376.1)" if d != "R4A" else "", min_side_yard_ft=8,
        min_combined_side_ft=20, min_rear_yard_ft=35, max_height_ft=35 if d != "R4A" else 35, max_stories=3,
        max_far_pct=far, max_bldg_coverage_pct=cov, height_setback_ratio_raw="3.0:1 (height:setback, max)",
        code_section=sec, source_url=B_URL,
        notes="Lot area is per dwelling unit. B17A-246/-258 tables list 40 ft height for 2-family; B17A-266 lists 35 ft - verify.")

# ---- Former Township, Schedule of Regulations (T10B-246, Attachment 3) ----
twp = {  # dist: area, width, depth, frontage, front, side, comb, rear, height, HSR, FAR
 "R-1": (87120, 200, 200, 200, 30, 20, "", 20, 35, "1:1.5", 10),
 "R-2": (65340, 175, 175, 175, 25, 15, "", 15, 35, "1:1.5", 12.5),
 "R-3": (43560, 150, 150, 150, 25, 15, "", 15, 35, "1:1.5", 15),
 "R-4": (32670, 125, 125, 125, 25, 15, "", 15, 35, "1:1.5", 15),
 "R-5": (21780, 100, 100, 100, 25, 15, "", 15, 35, "1:1", 20),
 "R-6": (10890, 85, 85, 85, 25, 15, "", 15, 35, "", 25),
 "R-7": (10890, 60, 60, 60, 25, 10, 25, 15, 35, "", 25),
 "R-8": (8500, 50, 50, 50, 25, 8, 20, 15, 35, "", 30),
 "R-9": (6500, 40, 40, 40, 25, 5, 15, 15, 35, "", 35),
 "R-A": (174240, 200, 300, 200, 50, 40, "", 40, "", "1:1.5", 6.5),
 "R-B": (130680, 200, 250, 200, 40, 35, "", 35, "", "1:1.5", 7.5),
}
for d, (a, w, dp, fr, f, s, cs, r, h, hsr, far) in twp.items():
    mp = "yes (T10B-252.1)" if d in ("R-5", "R-6", "R-7", "R-8", "R-9") else ""
    note = "Impervious coverage per T10B-246.1 sliding scale by lot size. T10B-255.2 design standards also apply."
    if d in ("R-A", "R-B"): note += " Height listed as (na) in schedule; see T10B-256.1 special provisions - verify."
    add(gis_zone=f"{d} T", district=d, former_muni="Township", dwelling_type="single_family",
        min_lot_area_sqft=a, min_lot_width_ft=w, min_lot_depth_ft=dp, min_lot_frontage_ft=fr, min_front_yard_ft=f,
        front_yard_mean_prevailing=mp, min_side_yard_ft=s, min_combined_side_ft=cs, min_rear_yard_ft=r,
        max_height_ft=h, max_far_pct=far, impervious_coverage_rule="T10B-246.1 (see impervious_coverage_township.csv)",
        height_setback_ratio_raw=(hsr + " (vertical:horizontal plane from lot lines, T10B-251)") if hsr else "",
        code_section="T10B-246 Schedule of Regulations", source_url=T_URL, notes=note)

with open(OUT / "residential_bulk_rules.csv", "w", newline="") as fh:
    wtr = csv.DictWriter(fh, fieldnames=COLS); wtr.writeheader(); wtr.writerows(rows)

# Township impervious coverage sliding scale (T10B-246.1)
imp = [(4, None, 14.0), (3, 4, 15.0), (2, 3, 17.0), (1.5, 2, 19.5), (1, 1.5, 22.5), (0.75, 1, 25.5),
       (0.5, 0.75, 29.0), (0.25, 0.5, 36.0), (0.1, 0.25, 49.5), (0, 0.1, 61.5)]
with open(OUT / "impervious_coverage_township.csv", "w", newline="") as fh:
    wtr = csv.writer(fh); wtr.writerow(["min_acres_incl", "max_acres_excl", "max_impervious_pct", "code_section"])
    for lo, hi, pct in imp: wtr.writerow([lo, "" if hi is None else hi, pct, "T10B-246.1"])

# Cross-cutting rules that modify the table
xr = [
 ("proportional_far", "both", "Undersized lot: adjusted FAR = FAR x (1 + (required_area - lot_area)/required_area)", "B17A-373(b); T10B-330"),
 ("nonconforming_lot_ok", "both", "Existing SF house on lot nonconforming as to area/frontage/width/depth may be enlarged if all other bulk rules met", "B17A-403(k)(1); T10B-255.2(k)(1)"),
 ("narrow_lot_setback_relief", "both", "Borough R4 / Twp R-9 / lots <=6,000 sf or <=60 ft wide: side-wall extension allowed if existing side yard >=50% of required (min 3 ft) and >=75% combined; <=15 ft long, 1 story", "B17A-403(k)(2); T10B-255.2(k)(2)"),
 ("narrow_lot_hsr", "both", "Lots <=45 ft wide: height-to-setback ratio 4.5:1", "B17A-403(k)(4); T10B-255.2(k)(4)"),
 ("nonconforming_height", "both", "SF/2F dwelling existing before 2018-12-01 nonconforming as to height may be enlarged without increasing it", "B17A-403(k)(6)"),
 ("projections", "both", "Eaves/chimneys/bay windows <=3 ft into setback; front porches <=8 ft into front yard; side/rear porches/decks <=4 ft; never <3 ft from side/rear line", "B17A-403(l)(2)"),
 ("ac_units_generators", "both", "No A/C condensers/generators in front yard; >=3 ft from side/rear lines (generators 5 ft)", "B17A-403(l)(4)"),
 ("first_floor_elevation", "both", "Lots <=1/2 acre: first-floor FFE <=48 in above average finished grade", "B17A-403(l)(1)"),
 ("mean_prevailing_front", "both", "Front setback = mean of same-side houses within 500 ft (drop max/min) when it differs >5 ft from the minimum", "B17A-376.1; T10B-252.1"),
 ("accessory_structures_twp", "Township", "Accessory: no front yard; <=100 sf & 10 ft -> 3 ft setback; <=20 ft -> 5 ft; <=25 ft/2 story -> principal setbacks; pools >250 sf -> 15 ft", "T10B-256.2"),
 ("borough_side_rear_min", "Borough", "Non-fire-resistive buildings need at least R4 side/rear yards", "B17A-376(b)"),
]
with open(OUT / "cross_cutting_rules.csv", "w", newline="") as fh:
    wtr = csv.writer(fh); wtr.writerow(["rule_id", "applies_to", "summary", "code_section"]); wtr.writerows(xr)
print(len(rows), "district rows")
