"""Step 5b: classify Zoning Board case blocks, dedupe to cases, match to parcels, compare with the screening.

Input : data/interim/zba_case_blocks.csv (from 09), data/processed/screening_parcels.csv
Output: data/processed/zba_cases.csv          one row per case (file number), rule-based variance tags
        data/processed/zba_issue_summary.csv  counts by variance type, district, outcome
        data/processed/zba_vs_screening.csv   for matched residential cases: case tag vs screening check
The LLM pass (10b_llm_extract_zba.py) writes the same tag columns, so the two can be compared.
"""
import re, pathlib
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]
P = ROOT / "data/processed"
b = pd.read_csv(ROOT / "data/interim/zba_case_blocks.csv", parse_dates=["meeting_date"])

# --- file number: also catch Z2020-918 style and normalise Z24-450 / ZB24-450 / Z2024-450 -> Z24-450
FN = re.compile(r"\bZ\s?B?\s?(20)?(\d{2})\s?-\s?(\d{2,4})\b", re.I)
def fileno(row):
    m = FN.search(f"{row.file_no or ''} {row.description}")
    return f"Z{m.group(2)}-{int(m.group(3))}" if m else None
b["file_no"] = b.apply(fileno, axis=1)

# --- variance tags (keyword rules on the formulaic agenda wording)
TAGS = {
 "side":          r"(smaller|minimum|one|single)\s+side|side\s*(yard)?\s*setback|side yard",
 "side_combined": r"combined\s+side|aggregate\s+side|total\s+side|both side",
 "rear":          r"rear\s*(yard)?\s*setback|rear yard(?!\s*addition)",
 "front":         r"front\s*(yard)?\s*setback|front yard|prevailing",
 "far":           r"floor area ratio|\bFAR\b|\bd\s*-?\s*\(\s*4\s*\)|\bd4\b",
 "hsr":           r"height[\s-]*to[\s-]*setback|height/setback|setback ratio",
 "coverage":      r"coverage|impervious",
 "height":        r"maximum (building )?height|height (limit|variance)|exceed\w* the (permitted )?height|\bd\s*-?\s*\(\s*6\s*\)|\bd6\b|number of stories",
 "lot_area":      r"lot area|lot size|undersized",
 "lot_width":     r"lot width|frontage|lot depth",
 "nbhd_standard": r"fa[cç]ade|side[\s-]facing wall|front[\s-]facing garage|motor court|garage setback|16\s*(ft|’|')",
 "use":           r"\bd\s*-?\s*\(\s*[1235]\s*\)|\bd[1235]\b|use variance|non-?conforming use|not a permitted use|conditional use|only one principal dwelling",
 "adu":           r"accessory dwelling|\bADU\b",
 "accessory":     r"accessory (structure|building)|detached garage|carport|shed|pool|patio|deck|fence|retaining wall|pergola|generator|a/?c unit|air condition|condenser|driveway|parking|batting cage",
 "site_plan":     r"site plan|site development|subdivision",
 "appeal":        r"appeal|interpretation|certificate of non-?conformity",
}
TAGS = {k: re.compile(v, re.I) for k, v in TAGS.items()}
DIM = ["side", "side_combined", "rear", "front", "far", "hsr", "coverage", "height", "lot_area", "lot_width"]
def tag(text):
    t = {k: bool(rx.search(text)) for k, rx in TAGS.items()}
    if re.search(r"exception to the required setbacks\b", text, re.I) and not any(t[k] for k in ("side", "rear", "front")):
        t["setback_unspecified"] = True
    t["unspecified"] = not any(t.values())
    return t

# --- one row per case: merge all blocks with the same file number (else address+year)
b["case_key"] = b.file_no.fillna(b.address + "|" + b.year.astype(str))
rows = []
for k, g in b.sort_values("meeting_date").groupby("case_key"):
    desc = max(g.description.fillna(""), key=len)
    text = " ".join(g.description.fillna(""))
    app = g[g.section == "application"].meeting_date
    res = g[g.section == "resolution"]
    oc = res.outcome_text.dropna()
    first = app.min() if len(app) else g.meeting_date.min()
    rr = dict(case_key=k, file_no=g.file_no.dropna().iloc[0] if g.file_no.notna().any() else None,
              address=g.address.iloc[0], block=g.block.dropna().iloc[0] if g.block.notna().any() else None,
              lot=g.lot.dropna().iloc[0] if g.lot.notna().any() else None,
              zone_text=g.zone_text.dropna().iloc[0] if g.zone_text.notna().any() else None,
              first_meeting=first, resolution_meeting=res.meeting_date.max() if len(res) else pd.NaT,
              n_hearings=g[g.section == "application"].meeting_date.nunique(),
              outcome=oc.iloc[-1] if len(oc) else ("on agenda, no resolution in data" if not len(res) else "resolution, outcome not stated"),
              year=int(first.year) if pd.notna(first) else int(g.year.iloc[0]), description=desc)
    rr.update(tag(text))
    rows.append(rr)
c = pd.DataFrame(rows)
for k in list(TAGS) + ["setback_unspecified", "unspecified"]:
    c[k] = c.get(k, False).fillna(False).astype(bool)
c["days_to_resolution"] = (c.resolution_meeting - c.first_meeting).dt.days
c.loc[c.days_to_resolution <= 0, "days_to_resolution"] = np.nan   # resolution-only cases (application before 2020)
c["n_dim_variances"] = c[DIM].sum(axis=1)
c["residential_bulk"] = c[DIM].any(axis=1) & ~c.use & ~c.site_plan

# --- match to screened parcels by block/lot, then by address
s = pd.read_csv(P / "screening_parcels.csv", dtype={"block": str, "lot": str})
def norm(x):
    if x is None or (isinstance(x, float) and np.isnan(x)): return None
    x = str(x).strip().split()[0].rstrip(".,")
    try: f = float(x)
    except ValueError: return x
    if f >= 1000 and "." not in str(x): f = f / 100   # "4703" written without decimal -> 47.03
    return f"{f:g}"
s["bk"] = s.block.map(norm) + "/" + s.lot.map(norm)
c["bk"] = c.block.map(norm) + "/" + c.lot.astype(str).str.split(r"\s*(?:&|and|,)\s*").str[0].map(norm)
def addr(a): return re.sub(r"\b(STREET|ST|AVENUE|AVE|ROAD|RD|LANE|LN|DRIVE|DR|PLACE|PL|COURT|CT|CIRCLE|WAY|TERRACE)\b\.?", "", str(a).upper()).replace(".", "").split(",")[0].strip()
s["ak"] = s.property_location.map(addr).str.replace(r"\s+", " ", regex=True)
c["ak"] = c.address.map(addr).str.replace(r"\s+", " ", regex=True).str.replace(r"^(\d+)-\d+", r"\1", regex=True)
bymap = s.drop_duplicates("bk").set_index("bk").propid
admap = s.drop_duplicates("ak").set_index("ak").propid
c["propid"] = c.bk.map(bymap)
c["match"] = np.where(c.propid.notna(), "block_lot", None)
m2 = c.propid.isna()
c.loc[m2, "propid"] = c.loc[m2, "ak"].map(admap)
c.loc[m2 & c.propid.notna(), "match"] = "address"
cols = ["propid", "zone", "has_rules", "year_built", "building_status", "lot_status"] + [x for x in s.columns if x.startswith("chk_")]
c = c.merge(s[cols], on="propid", how="left")
c.drop(columns=["bk", "ak"]).to_csv(P / "zba_cases.csv", index=False)

# --- summaries
issue = []
for k in DIM + ["nbhd_standard", "setback_unspecified", "unspecified", "use", "adu", "accessory", "site_plan", "appeal"]:
    sub = c[c[k]]
    issue.append(dict(issue=k, cases=len(sub), share_of_cases=round(len(sub) / len(c), 3),
                      approved=int(sub.outcome.str.startswith("approved").sum()), denied=int((sub.outcome == "denied").sum()),
                      median_days=sub.days_to_resolution.median()))
pd.DataFrame(issue).to_csv(P / "zba_issue_summary.csv", index=False)

# --- case vs screening: for residential bulk cases on screened parcels
PAIRS = [("side", "chk_side"), ("side_combined", "chk_side_combined"), ("rear", "chk_rear"), ("front", "chk_front"),
         ("far", "chk_far"), ("coverage", "chk_coverage"), ("lot_area", "chk_lot_area"), ("lot_width", "chk_lot_width")]
r = c[c.residential_bulk & (c.has_rules == True)]
cmp = []
for tg, ck in PAIRS:
    for asked in (True, False):
        sub = r[r[tg] == asked]
        vc = sub[ck].value_counts()
        cmp.append(dict(rule=tg, case_requested=asked, n=len(sub), **{st: int(vc.get(st, 0)) for st in ("may_conflict", "verify", "meets", "not_checked")}))
pd.DataFrame(cmp).to_csv(P / "zba_vs_screening.csv", index=False)

print(len(c), "cases;", c.propid.notna().sum(), "matched to parcels", c.match.value_counts().to_dict())
print("residential bulk cases on screened parcels:", len(r))
print(pd.DataFrame(issue).to_string(index=False))
print(c.outcome.value_counts().to_string())
print("days to resolution median", c.days_to_resolution.median(), "n", c.days_to_resolution.notna().sum())
print(pd.DataFrame(cmp).to_string(index=False))
