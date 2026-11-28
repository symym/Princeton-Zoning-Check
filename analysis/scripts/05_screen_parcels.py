"""Step 3: screen Princeton residential parcels against dimensional zoning rules.

For each single-family / two-family residential parcel (tax class 2, condos excluded) we compute
lot area, width, depth, frontage, building setbacks (from Microsoft ML footprints), FAR (assessor
building SF), building coverage and a rough height check, then compare each to the district rule.

Each check gets one of:
  meets         - clearly satisfies the rule, beyond the measurement tolerance
  may_conflict  - clearly falls short, beyond the tolerance
  verify        - within tolerance, or the data is too uncertain to call
  not_checked   - no data / rule not applicable
Results are screening estimates from GIS + aerial-derived data, NOT zoning determinations.

Outputs (data/processed/):
  screening_parcels.geojson   parcel-level results (internal use / pre-check tool lookups)
  screening_parcels.csv       same, without geometry
  summary_by_district.csv     counts by district and overall status
  summary_by_rule.csv         counts by district x rule x status
"""
import math, pathlib, re, warnings
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString, MultiLineString, box
from shapely.ops import unary_union, nearest_points

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW, RULES, OUT = ROOT / "data/raw", ROOT / "data/rules", ROOT / "data/processed"
OUT.mkdir(exist_ok=True)
CRS = 3424  # NJ State Plane, US feet

# ---- tolerances (data error budget) ----
TOL_SETBACK_FT = 3.0     # footprint/parcel misalignment is typically 1-3 ft
TOL_AREA = 0.03          # 3% of required lot area
TOL_DIM = 0.05           # 5% of required width/depth/frontage
TOL_FAR = 0.10           # 10% of allowed FAR (assessor SF != code gross floor area)
MIN_PRINCIPAL_SQFT = 400 # smaller footprints treated as accessory

def status(value, required, tol, higher_is_ok=True):
    """Compare a measured value to a requirement with an absolute tolerance."""
    if value is None or required is None or (isinstance(value, float) and math.isnan(value)) \
       or (isinstance(required, float) and math.isnan(required)):
        return "not_checked"
    m = (value - required) if higher_is_ok else (required - value)
    return "meets" if m >= tol else ("may_conflict" if m <= -tol else "verify")

# ------------------------------------------------------------------ load
print("loading ...")
rules = pd.read_csv(RULES / "residential_bulk_rules.csv")
imp = pd.read_csv(RULES / "impervious_coverage_township.csv")
zones = gpd.read_file(RAW / "zoning_districts_2026.geojson").to_crs(CRS)
zones["Zone"] = zones.Zone.str.strip()
clusters = gpd.read_file(RAW / "cluster_developments.geojson").to_crs(CRS)
overlays = gpd.read_file(RAW / "zoning_overlays.geojson").to_crs(CRS)
overlays["OVERLAY"] = overlays.OVERLAY.str.strip()
allp = gpd.read_file(RAW / "parcels_2025.geojson").to_crs(CRS)
allp["geometry"] = allp.geometry.buffer(0)
fp = gpd.read_file(RAW / "ms_building_footprints.geojson").to_crs(CRS)
cama = gpd.read_file(RAW / "cama_buildings.geojson")

# all parcels dissolved by propid (used to find neighbours / interior lot lines)
allp = allp.dissolve(by="propid", as_index=False, aggfunc="first")
sindex = allp.sindex

# Street right-of-way = land inside the town not covered by any parcel. Gaps between misaligned
# parcels also show up here, so remove slivers narrower than ~16 ft with a morphological opening.
town = gpd.read_file(RAW / "municipal_boundary.geojson").to_crs(CRS).geometry.union_all().buffer(300)
row_raw = town.difference(unary_union(list(allp.geometry.buffer(0.5))))
STREET_BUF_FT = 4.0
ROW_ZONE = row_raw.buffer(-8).buffer(8.5 + STREET_BUF_FT)
# chop the (huge, connected) street network into 500 ft tiles so per-parcel lookups stay fast
x0, y0, x1, y1 = ROW_ZONE.bounds
tiles = [box(x, y, x + 500, y + 500) for x in np.arange(x0, x1, 500) for y in np.arange(y0, y1, 500)]
row_index = gpd.GeoSeries([ROW_ZONE.intersection(t) for t in tiles], crs=CRS)
row_index = row_index[~row_index.is_empty].reset_index(drop=True)
row_sindex = row_index.sindex


# ------------------------------------------------------------------ residential parcels
# Tax class 2 is "residential", but houses owned by churches, charities, schools or the University are tax
# exempt (class 15A-15F) and follow the same zoning rules. Include those whose assessor description is a
# one- or two-family house (e.g. "1SFR2G", "2.5S F"), not dorms, offices or institutional buildings.
HOUSE_DESC = r"^\s*\d(?:[.\s]?\d(?:/\d)?)?\s*S\s?F"
NOT_HOUSE = r"DORM|ACAD|ADMIN|OFFICE|UNIT|\d,?\d{3}\s?SF|POLI|MUNI"
desc = allp.building_description.fillna("")
exempt_house = (allp.property_class.fillna("").str.startswith("15") & desc.str.match(HOUSE_DESC)
                & ~desc.str.contains(NOT_HOUSE, case=False) & ~allp.property_location.fillna("").str.contains("UNIT|APT"))
res = allp[((allp.property_class == "2") | exempt_house) & ~allp.qualifier.fillna("").str.upper().str.startswith("C")].copy()
res["tax_exempt"] = res.property_class != "2"
res = res[res.geometry.area > 500].copy()
res["lot_area_sqft"] = res.geometry.area
rp = res.copy(); rp["geometry"] = res.geometry.representative_point()
rp = gpd.sjoin(rp, zones[["Zone", "geometry"]], predicate="within", how="left").drop(columns="index_right")
rp = rp[~rp.index.duplicated()]
res["zone"] = rp["Zone"]
# share of the lot inside its assigned zone (split-zoned lots get flagged)
zd = zones.dissolve(by="Zone")
res["zone_share"] = [ (g.intersection(zd.geometry[z]).area / g.area) if isinstance(z, str) and z in zd.index else np.nan
                      for g, z in zip(res.geometry, res.zone)]
res["in_cluster"] = res.index.isin(gpd.sjoin(rp[["geometry"]], clusters[["geometry"]], predicate="within").index)
ov = gpd.sjoin(rp[["geometry"]], overlays[["OVERLAY", "geometry"]], predicate="within")
res["overlays"] = ov.groupby(level=0).OVERLAY.apply(lambda s: ";".join(sorted(set(s)))).reindex(res.index).fillna("")

# dwelling type -> rule row
res["dwelling_units"] = pd.to_numeric(res.dwelling_units, errors="coerce").fillna(1)
res["dwelling_type"] = np.where(res.dwelling_units >= 2, "two_family", "single_family")
r_idx = rules.set_index(["gis_zone", "dwelling_type"])
def rule_for(z, dt):
    if (z, dt) in r_idx.index: return r_idx.loc[(z, dt)]
    if (z, "single_family") in r_idx.index and dt == "single_family": return r_idx.loc[(z, dt)]
    return None

# stories from assessor building description, e.g. "2S F 2G", "1.5SF", "2.5S2G"
def stories(desc):
    m = re.match(r"^\s*(\d(?:\.\d)?)\s*S", str(desc or ""))
    return float(m.group(1)) if m else np.nan
res["stories_assessor"] = res.building_description.map(stories)

# assessor building SF (several CAMA rows can share a propid; take the max to avoid double counting)
cama_sf = cama[cama.NUMBER_BUILDINGSF > 0].groupby("propid").NUMBER_BUILDINGSF.max()
cama_yr = cama[cama.YEARBUILT > 1600].groupby("propid").YEARBUILT.min()
res["bldg_sqft_assessor"] = res.propid.map(cama_sf)
res["year_built"] = res.propid.map(cama_yr)

# footprints -> parcels: assign each footprint to the residential parcel holding most of its area
fp["fp_area"] = fp.geometry.area
ov_fp = gpd.overlay(fp.reset_index()[["index", "geometry"]], res.reset_index()[["index", "geometry"]].rename(columns={"index": "pidx"}),
                    how="intersection", keep_geom_type=True)
ov_fp["a"] = ov_fp.geometry.area
best = ov_fp.sort_values("a").groupby("index").tail(1).set_index("index")
fp["pidx"] = best["pidx"]
fp["inside_frac"] = (best["a"] / fp["fp_area"]).reindex(fp.index)
fp.loc[fp.inside_frac < 0.5, "pidx"] = np.nan    # mostly on a non-residential/other lot
fp_by_parcel = {k: g for k, g in fp.dropna(subset=["pidx"]).groupby("pidx")}
# best house outline per lot, chosen across OpenStreetMap, USA Structures and Microsoft (04b_pick_footprints.py)
ho = gpd.read_file(OUT / "house_outlines.geojson").to_crs(CRS).set_index("propid")

# ------------------------------------------------------------------ geometry helpers
def edges_of(line):
    """Split (Multi)LineString into individual straight 2-point segments."""
    out = []
    geoms = line.geoms if hasattr(line, "geoms") else [line]
    for g in geoms:
        if g.is_empty or g.geom_type not in ("LineString", "LinearRing"): continue
        c = list(g.coords)
        out += [LineString([c[i], c[i + 1]]) for i in range(len(c) - 1) if c[i] != c[i + 1]]
    return out

def angle(seg):
    (x0, y0), (x1, y1) = seg.coords[0], seg.coords[-1]
    return math.degrees(math.atan2(y1 - y0, x1 - x0)) % 180

def adiff(a, b):
    d = abs(a - b) % 180
    return min(d, 180 - d)

def lot_lines(idx, geom):
    """Return (street_line, interior_edges) for a parcel: street = boundary within 4 ft of the right-of-way."""
    boundary = geom.boundary
    near_row = row_index.iloc[row_sindex.query(geom)]
    if not len(near_row):
        return None, edges_of(boundary)
    row_zone = unary_union(list(near_row))
    street_edges = [e for e in edges_of(boundary.intersection(row_zone)) if e.length >= 3]
    interior = [e for e in edges_of(boundary.difference(row_zone)) if e.length >= 1]
    return (MultiLineString(street_edges) if street_edges else None), interior

# ------------------------------------------------------------------ main loop
recs, envelopes, footprints_out = [], [], []
print(f"screening {len(res)} residential parcels ...")
for n, (idx, row) in enumerate(res.iterrows()):
    g = row.geometry; z = row.zone
    rule = rule_for(z, row.dwelling_type)
    rec = dict(idx=idx, propid=row.propid, zone=z, dwelling_type=row.dwelling_type,
               lot_area_sqft=round(row.lot_area_sqft), has_rules=rule is not None)
    # lot dimensions from minimum rotated rectangle
    mrr = g.minimum_rotated_rectangle
    c = list(mrr.exterior.coords)
    s1, s2 = LineString(c[0:2]).length, LineString(c[1:3]).length
    regular = g.area / mrr.area if mrr.area else 0
    street, interior = lot_lines(idx, g)
    frontage = street.length if street is not None else 0.0
    n_street_sides = 0
    if street is not None:
        angs = sorted(angle(e) for e in street.geoms if e.length > 15)
        groups = []
        for a in angs:
            if not any(adiff(a, b) < 30 for b in groups): groups.append(a)
        n_street_sides = len(groups)
    # width ~ rectangle side most parallel to the street; depth = the other
    if street is not None and len(street.geoms):
        main = max(street.geoms, key=lambda e: e.length)
        a_front = angle(main)
        e1 = LineString(c[0:2])
        if adiff(angle(e1), a_front) < 45: width, depth = s1, s2
        else: width, depth = s2, s1
    else:
        width, depth = min(s1, s2), max(s1, s2)
    rec.update(lot_width_ft=round(width, 1), lot_depth_ft=round(depth, 1), frontage_ft=round(frontage, 1),
               corner_or_through=n_street_sides >= 2, lot_regularity=round(regular, 2))

    # buildings
    fps = fp_by_parcel.get(idx)      # Microsoft outlines: used for sheds/garages (coverage)
    princ = ho.loc[row.propid] if row.propid in ho.index else None
    if princ is not None:
        pg = princ.geometry
        rec["principal_fp_sqft"] = round(pg.area)
        rec["principal_inside_frac"] = round(pg.intersection(g).area / pg.area, 2) if pg.area else np.nan
        # height: the Microsoft model estimate where it has this house (consistent across town), else the
        # outline source's own height
        hm = np.nan
        if fps is not None:
            big = fps[fps.fp_area >= MIN_PRINCIPAL_SQFT]
            big = big[big.geometry.intersects(pg)]
            if len(big): hm = big.loc[big.fp_area.idxmax()].height_m
        if not (hm and hm > 0): hm = princ.height_m
        rec["height_est_ft"] = round(hm * 3.281, 1) if hm and hm > 0 else np.nan
        rec.update(outline_source=princ.source, outline_confidence=princ.confidence, outline_split=bool(princ.split))
        acc = 0.0
        if fps is not None:   # accessory buildings that don't overlap the chosen house outline
            for ag in fps.geometry:
                if ag.intersection(pg).area < 0.3 * ag.area: acc += ag.intersection(g).area
        rec["bldg_footprint_sqft"] = round(pg.intersection(g).area + acc)
    elif fps is not None:
        rec["bldg_footprint_sqft"] = round(fps.geometry.intersection(g).area.sum())
    else:
        rec["bldg_footprint_sqft"] = 0

    # setbacks
    if princ is not None and street is not None:
        b = princ.geometry
        rec["front_setback_ft"] = round(b.distance(street), 1)
        side_l, side_r, rear = [], [], []
        if interior:
            p_b, p_s = nearest_points(b.centroid, street)
            nx, ny = p_s.x - p_b.x, p_s.y - p_b.y  # toward the street
            nrm = math.hypot(nx, ny) or 1
            nx, ny = nx / nrm, ny / nrm
            maxd = max(e.centroid.distance(street) for e in interior) or 1
            for e in interior:
                d_front = e.centroid.distance(street)
                parallel_to_front = adiff(angle(e), (math.degrees(math.atan2(ny, nx)) + 90) % 180) < 35
                dist = b.distance(e)
                if parallel_to_front and d_front > 0.5 * maxd:
                    rear.append(dist)
                else:
                    vx, vy = e.centroid.x - b.centroid.x, e.centroid.y - b.centroid.y
                    (side_l if (nx * vy - ny * vx) > 0 else side_r).append(dist)
        if rear: rec["rear_setback_ft"] = round(min(rear), 1)
        if side_l and side_r:
            rec["side_min_ft"] = round(min(min(side_l), min(side_r)), 1)
            rec["side_combined_ft"] = round(min(side_l) + min(side_r), 1)
        elif side_l or side_r:
            rec["side_min_ft"] = round(min(side_l or side_r), 1)

    # FAR
    if row.bldg_sqft_assessor and row.bldg_sqft_assessor > 0:
        rec["far_pct"] = round(100 * row.bldg_sqft_assessor / row.lot_area_sqft, 1)
    rec["stories_assessor"] = row.stories_assessor

    # ------------------------------ compare with rules
    if rule is not None:
        req_area = rule.min_lot_area_sqft
        rec["chk_lot_area"] = status(row.lot_area_sqft, req_area, TOL_AREA * req_area)
        unreliable_dims = regular < 0.8 or street is None
        rec["dims_unreliable"] = bool(unreliable_dims)
        for key, val, req in [("chk_lot_width", width, rule.min_lot_width_ft),
                              ("chk_lot_depth", depth, rule.min_lot_depth_ft),
                              ("chk_frontage", frontage, rule.min_lot_frontage_ft)]:
            s = status(val, req, TOL_DIM * req) if not pd.isna(req) else "not_checked"
            if unreliable_dims and s != "not_checked": s = "verify"
            rec[key] = s
        # setbacks (corner/through lots: every street side is a front yard -> side/rear ambiguous)
        rec["chk_front"] = status(rec.get("front_setback_ft"), rule.min_front_yard_ft, TOL_SETBACK_FT)
        if rec["chk_front"] != "not_checked" and isinstance(rule.front_yard_mean_prevailing, str):
            if rec["chk_front"] == "may_conflict": rec["chk_front"] = "verify"   # prevailing setback may allow it
        rec["chk_side"] = status(rec.get("side_min_ft"), rule.min_side_yard_ft, TOL_SETBACK_FT)
        rec["chk_side_combined"] = status(rec.get("side_combined_ft"), rule.min_combined_side_ft, TOL_SETBACK_FT) \
            if not pd.isna(rule.min_combined_side_ft) else "not_checked"
        rec["chk_rear"] = status(rec.get("rear_setback_ft"), rule.min_rear_yard_ft, TOL_SETBACK_FT)
        if rec["corner_or_through"]:
            for k in ("chk_front", "chk_side", "chk_side_combined", "chk_rear"):
                if rec[k] == "may_conflict": rec[k] = "verify"
        # footprint crossing the lot line by >5% = parcel/footprint misregistration (or a real encroachment);
        # either way the measured setback can't be trusted
        # a setback under 1 ft usually means misregistration or an attached/party-wall house
        tiny = min([v for v in (rec.get("front_setback_ft"), rec.get("side_min_ft"), rec.get("rear_setback_ft"))
                    if v is not None and not pd.isna(v)] or [99]) < 1.0
        # a low-confidence outline (sources disagree, or its size doesn't match tax records) can't settle a yard
        if rec.get("outline_confidence") == "low":
            for k in ("chk_front", "chk_side", "chk_side_combined", "chk_rear"):
                if rec[k] in ("may_conflict", "meets"): rec[k] = "verify"
        # an outline cut at the lot line is an attached house: 0 ft at the party wall is normal
        split_party = rec.get("outline_split") and (rec.get("side_min_ft") or 99) < 1.0
        if split_party and rec["chk_side"] == "may_conflict": rec["chk_side"] = "verify"
        if rec.get("principal_inside_frac", 1) < 0.95 or tiny:
            for k in ("chk_front", "chk_side", "chk_side_combined", "chk_rear"):
                if rec[k] == "may_conflict": rec[k] = "verify"
        # FAR, with proportional FAR on undersized lots (B17A-373(b) / T10B-330)
        far = rule.max_far_pct
        if not pd.isna(far):
            if row.lot_area_sqft < req_area and row.dwelling_type == "single_family":
                far = far * (1 + (req_area - row.lot_area_sqft) / req_area)
            rec["far_allowed_pct"] = round(far, 1)
            rec["chk_far"] = status(rec.get("far_pct"), far, TOL_FAR * far, higher_is_ok=False)
        else:
            rec["chk_far"] = "not_checked"
        # coverage: Township = impervious sliding scale (buildings only measured); Borough R4A = building coverage
        cov = 100 * rec["bldg_footprint_sqft"] / row.lot_area_sqft
        rec["bldg_coverage_pct"] = round(cov, 1)
        if isinstance(rule.impervious_coverage_rule, str):
            acres = row.lot_area_sqft / 43560
            lim = imp[(imp.min_acres_incl <= acres)].sort_values("min_acres_incl").iloc[-1].max_impervious_pct
            rec["coverage_limit_pct"] = lim
            rec["chk_coverage"] = ("may_conflict" if cov > lim + 2 else
                                   "verify" if cov > 0.6 * lim else "meets") if (fps is not None or princ is not None) else "not_checked"
        elif not pd.isna(rule.max_bldg_coverage_pct):
            lim = rule.max_bldg_coverage_pct; rec["coverage_limit_pct"] = lim
            rec["chk_coverage"] = status(cov, lim, 2, higher_is_ok=False) if (fps is not None or princ is not None) else "not_checked"
        else:
            rec["chk_coverage"] = "not_checked"
        # townhouse lots drawn around the house itself: coverage is controlled for the whole development
        rec["attached"] = bool(rec.get("outline_split")) or (rec.get("principal_fp_sqft") or 0) > 0.7 * row.lot_area_sqft
        if rec["attached"] and row.lot_area_sqft < 4000 and rec["chk_coverage"] == "may_conflict":
            rec["chk_coverage"] = "verify"
        # height: ML height estimates are noisy (+/- several ft), so they can only clear or flag for review
        h, hmax = rec.get("height_est_ft"), rule.max_height_ft
        if pd.isna(hmax) or h is None or pd.isna(h): rec["chk_height"] = "not_checked"
        else: rec["chk_height"] = "meets" if h <= hmax - 8 else "verify"
        if not pd.isna(rule.max_stories) and not pd.isna(row.stories_assessor) and row.stories_assessor > rule.max_stories:
            rec["chk_height"] = "may_conflict"
        # buildable envelope (for the resident tool): lot minus the front yard along every street edge and the
        # rear/side yards along interior edges, classified from the lot centroid. Combined side yards,
        # mean prevailing front setback, height-to-setback ratio and projections are NOT applied.
        if street is not None and interior:
            p_b, p_s = nearest_points(g.centroid, street)
            nx, ny = p_s.x - p_b.x, p_s.y - p_b.y; nrm = math.hypot(nx, ny) or 1
            perp = (math.degrees(math.atan2(ny / nrm, nx / nrm)) + 90) % 180
            maxd = max(e.centroid.distance(street) for e in interior) or 1
            cuts = [street.buffer(rule.min_front_yard_ft, cap_style=2)]
            for e in interior:
                is_rear = adiff(angle(e), perp) < 35 and e.centroid.distance(street) > 0.5 * maxd
                cuts.append(e.buffer(rule.min_rear_yard_ft if is_rear else rule.min_side_yard_ft, cap_style=2))
            env = g.difference(unary_union(cuts)).buffer(0)
            if not env.is_empty and env.area > 50:
                envelopes.append(dict(idx=idx, geometry=env))
                rec["envelope_sqft"] = round(env.area)
        if princ is not None:
            footprints_out.append(dict(idx=idx, geometry=princ.geometry))
        # data-quality downgrades
        if row.zone_share < 0.9 or row.in_cluster:
            for k in [k for k in rec if k.startswith("chk_")]:
                if rec[k] == "may_conflict": rec[k] = "verify"
    recs.append(rec)
    if n % 1000 == 0: print(" ", n)

df = pd.DataFrame(recs).set_index("idx")
chk = [c for c in df.columns if c.startswith("chk_")]
def overall(r):
    if not r.has_rules: return "rules_not_available"
    v = set(r[chk].dropna())
    if "may_conflict" in v: return "may_conflict"
    # never call a lot "meets" when its setbacks could not be measured
    if "verify" in v or (r[["chk_front", "chk_side", "chk_rear"]] == "not_checked").any(): return "verify"
    return "meets"
df["overall"] = df.apply(overall, axis=1)
# Lot-dimension issues (area/width/depth/frontage) vs building issues (setbacks, FAR, coverage, height).
# The distinction matters: an existing house on an undersized lot may still be enlarged if all other
# bulk rules are met (B17A-403(k)(1)), so building issues are what usually trigger a variance.
LOT = ["chk_lot_area", "chk_lot_width", "chk_lot_depth", "chk_frontage"]
BLD = [c for c in chk if c not in LOT]
def group_status(r, cols):
    if not r.has_rules: return "rules_not_available"
    v = set(r[cols].dropna())
    return "may_conflict" if "may_conflict" in v else ("verify" if "verify" in v else
           "meets" if "meets" in v else "not_checked")
df["lot_status"] = df.apply(lambda r: group_status(r, LOT), axis=1)
df["building_status"] = df.apply(lambda r: group_status(r, BLD), axis=1)
df["n_may_conflict"] = (df[chk] == "may_conflict").sum(axis=1)
df["conflict_rules"] = df[chk].apply(lambda r: ";".join(c[4:] for c, v in r.items() if v == "may_conflict"), axis=1)

meta = res[["pamspin", "block", "lot", "qualifier", "property_location", "building_description", "year_built",
            "bldg_sqft_assessor", "zone_share", "in_cluster", "overlays", "tax_exempt", "geometry"]]
out = gpd.GeoDataFrame(meta.join(df.drop(columns=["propid"]), how="inner"), geometry="geometry", crs=CRS)
out.insert(0, "propid", res.loc[out.index, "propid"])
out.to_crs(4326).to_file(OUT / "screening_parcels.geojson", driver="GeoJSON")
out.drop(columns="geometry").to_csv(OUT / "screening_parcels.csv", index=False)
for name, items in (("buildable_envelopes", envelopes), ("principal_footprints", footprints_out)):
    e = gpd.GeoDataFrame(items, geometry="geometry", crs=CRS)
    e["propid"] = res.loc[e.idx, "propid"].values
    e.drop(columns="idx").to_crs(4326).to_file(OUT / f"{name}.geojson", driver="GeoJSON")

# summaries
s1 = pd.concat({
    "overall": pd.crosstab(out.zone.fillna("none"), out.overall, margins=True, margins_name="TOTAL"),
    "lot": pd.crosstab(out.zone.fillna("none"), out.lot_status, margins=True, margins_name="TOTAL"),
    "building": pd.crosstab(out.zone.fillna("none"), out.building_status, margins=True, margins_name="TOTAL"),
}, axis=1).fillna(0).astype(int)
s1.to_csv(OUT / "summary_by_district.csv")
covered = out[out.has_rules]
s2 = covered.melt(id_vars="zone", value_vars=chk, var_name="rule", value_name="status")
s2 = s2.groupby(["zone", "rule", "status"]).size().unstack(fill_value=0)
s2.to_csv(OUT / "summary_by_rule.csv")
tot = covered.melt(value_vars=chk, var_name="rule", value_name="status").groupby(["rule", "status"]).size().unstack(fill_value=0)
print("\n=== overall ==="); print(out.overall.value_counts())
print("\n=== by rule (covered parcels) ==="); print(tot)
