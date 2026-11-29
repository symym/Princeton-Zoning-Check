"""Step 8: check a run against the results reported in the README, poster and report.

Compares
  1. headline numbers recomputed from data/processed/ with expected/headline.json, and
  2. the aggregate tables in data/processed/ with the copies in expected/ (same rows and values).
Prints PASS/FAIL per item and exits with status 1 if anything differs.
`python scripts/14_check_outputs.py --write-expected` refreshes expected/ from the current run (only do this
after an intended change, and say so in the commit message)."""
import json, pathlib, shutil, sys
import pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]
P, EXP = ROOT / "data/processed", ROOT / "expected"
TABLES = ["summary_by_district.csv", "summary_by_rule.csv", "zba_issue_summary.csv", "zba_validation.csv",
          "zba_by_district.csv", "zba_vs_screening.csv", "zba_vs_screening_rates.csv"]

def headline():
    s = pd.read_csv(P / "screening_parcels.csv", low_memory=False)
    r = s[s.has_rules.astype(str) == "True"]
    b = r.building_status.value_counts()
    rules = r.conflict_rules.fillna("").str.split(";").explode().str.strip()
    boro = r.zone.astype(str).str.endswith(" B")
    flag = r.building_status == "may_conflict"
    c = pd.read_csv(P / "zba_cases.csv")
    v = pd.read_csv(P / "zba_validation.csv"); v = v[v.method == "rules"]
    tp, fp, fn = v.tp.sum(), v.fp.sum(), v.fn.sum()
    return {
        "screened_house_lots": int(len(s)),
        "lots_in_districts_with_rules": int(len(r)),
        "building_may_conflict": int(b.get("may_conflict", 0)),
        "building_verify": int(b.get("verify", 0)),
        "building_meets": int(b.get("meets", 0)),
        "lot_may_conflict": int((r.lot_status == "may_conflict").sum()),
        "building_conflicts_by_rule": {k: int((rules == k).sum()) for k in ["side", "side_combined", "far", "rear", "front", "coverage"]},
        "building_conflict_share_borough_pct": round(100 * flag[boro].mean()),
        "building_conflict_share_township_pct": round(100 * flag[~boro].mean()),
        "zba_cases": int(len(c)),
        "zba_cases_matched_to_parcels": int(c.propid.notna().sum()),
        "zba_validation_cases": int(len(pd.read_csv(ROOT / "data/interim/zba_validation_gold.csv"))),
        "zba_tag_micro_precision": round(float(tp / (tp + fp)), 2),
        "zba_tag_micro_recall": round(float(tp / (tp + fn)), 2),
    }

def same_table(a, b):
    x, y = pd.read_csv(a, dtype=str).fillna(""), pd.read_csv(b, dtype=str).fillna("")
    if x.shape != y.shape or list(x.columns) != list(y.columns): return False
    for col in x.columns:
        nx, ny = pd.to_numeric(x[col], errors="coerce"), pd.to_numeric(y[col], errors="coerce")
        num = nx.notna() & ny.notna()
        if not ((nx[num] - ny[num]).abs() <= 1e-6 + 1e-6 * ny[num].abs()).all(): return False
        if not (x[col][~num] == y[col][~num]).all(): return False
    return True

h = headline()
if "--write-expected" in sys.argv:
    EXP.mkdir(exist_ok=True)
    (EXP / "headline.json").write_text(json.dumps(h, indent=2) + "\n")
    for t in TABLES: shutil.copy(P / t, EXP / t)
    print("expected/ refreshed"); sys.exit(0)

want = json.loads((EXP / "headline.json").read_text())
bad = 0
for k, v in want.items():
    ok = h.get(k) == v; bad += not ok
    print(("PASS " if ok else "FAIL ") + f"{k}: {h.get(k)}" + ("" if ok else f" (expected {v})"))
for t in TABLES:
    ok = (P / t).exists() and same_table(P / t, EXP / t); bad += not ok
    print(("PASS " if ok else "FAIL ") + f"table {t}")
print("\nAll checks passed." if not bad else f"\n{bad} check(s) differ from expected/.")
sys.exit(1 if bad else 0)
