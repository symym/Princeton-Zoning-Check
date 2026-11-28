"""Step 4a: package screening results for the web app (app/data/*.js).

- hexes.js     neighbourhood summaries on a ~800 ft hexagon grid (about 38 acres); cells with < MIN_N screened homes are
               suppressed so no small group of homes can be singled out
- parcels.js   simplified parcel shapes + measured values + check statuses for screened homes, plus outline-only
               records (with a reason code) for every other lot in town
- rules.js     district rules, Township impervious scale and cross-cutting rules
- zones.js     simplified zoning district outlines
Data is written as JS (window.X = ...) so index.html also works when opened straight from disk.
"""
import json, math, pathlib, warnings
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import Polygon
warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[1]
P, RULES, APP = ROOT / "data/processed", ROOT / "data/rules", ROOT / "app/data"
APP.mkdir(parents=True, exist_ok=True)
CRS, HEX_R, MIN_N = 3424, 800.0, 10   # hex circumradius in ft; minimum homes per displayed cell

def dump(name, obj):
    (APP / f"{name}.js").write_text(f"window.{name.upper()} = " + json.dumps(obj, separators=(",", ":")) + ";\n")

s = gpd.read_file(P / "screening_parcels.geojson").to_crs(CRS)

# ---------------- hexagons
x0, y0, x1, y1 = s.total_bounds
w, h = 2 * HEX_R, math.sqrt(3) * HEX_R   # flat-topped hexes
hexes, col = [], 0
x = x0 - w
while x < x1 + w:
    yoff = 0 if col % 2 == 0 else h / 2
    y = y0 - h + yoff
    while y < y1 + h:
        hexes.append(Polygon([(x + HEX_R * math.cos(math.radians(a)), y + HEX_R * math.sin(math.radians(a)))
                              for a in range(0, 360, 60)]))
        y += h
    x += 1.5 * HEX_R; col += 1
grid = gpd.GeoDataFrame({"hid": range(len(hexes))}, geometry=hexes, crs=CRS)
pts = s[s.has_rules].copy(); pts["geometry"] = pts.geometry.representative_point()
j = gpd.sjoin(pts, grid, predicate="within")
BLD_RULES = ["side", "side_combined", "far", "rear", "front", "coverage", "height"]
LOT_RULES = ["lot_area", "lot_width", "lot_depth", "frontage"]
def agg(g):
    n = len(g)
    out = {"n": n}
    if n < MIN_N: return out
    out["bld"] = round((g.building_status == "may_conflict").mean(), 3)
    out["bldv"] = round((g.building_status == "verify").mean(), 3)
    out["lot"] = round((g.lot_status == "may_conflict").mean(), 3)
    for r in BLD_RULES + LOT_RULES:
        out["r_" + r] = round((g["chk_" + r] == "may_conflict").mean(), 3)
    out["zones"] = ", ".join(g.zone.value_counts().index[:3])
    return out
stats = pd.DataFrame({hid: agg(g) for hid, g in j.groupby("hid")}).T
stats.index.name = "hid"
cells = grid.set_index("hid").join(stats, how="inner").reset_index()
cells = cells.to_crs(4326)
cells["geometry"] = cells.geometry.apply(lambda g: Polygon([(round(a, 6), round(b, 6)) for a, b in g.exterior.coords]))
feat = []
for _, r in cells.iterrows():
    props = {k: (None if (isinstance(v, float) and np.isnan(v)) else v) for k, v in r.drop(["geometry", "hid"]).items()}
    props["n"] = int(props["n"])
    if props["n"] < MIN_N:  # suppressed: keep only that it exists
        props = {"n": None}
    feat.append({"type": "Feature", "properties": props, "geometry": json.loads(gpd.GeoSeries([r.geometry]).to_json())["features"][0]["geometry"]})
dump("hexes", {"type": "FeatureCollection", "features": feat})
print("hexes:", len(feat), "shown:", sum(f["properties"]["n"] is not None for f in feat))

# ---------------- parcels (pre-check lookups)
keep = ["propid", "property_location", "zone", "dwelling_type", "has_rules", "tax_exempt", "year_built", "building_description",
        "lot_area_sqft", "lot_width_ft", "lot_depth_ft", "frontage_ft", "corner_or_through", "lot_regularity",
        "in_cluster", "zone_share", "overlays", "front_setback_ft", "side_min_ft", "side_combined_ft", "rear_setback_ft",
        "bldg_sqft_assessor", "far_pct", "far_allowed_pct", "bldg_coverage_pct", "coverage_limit_pct",
        "height_est_ft", "stories_assessor", "principal_inside_frac", "overall", "lot_status", "building_status",
        "envelope_sqft", "bldg_footprint_sqft", "principal_fp_sqft", "outline_source", "outline_confidence", "outline_split", "attached", "dims_unreliable"] + \
       [c for c in s.columns if c.startswith("chk_")]
pp = s[keep + ["geometry"]].copy()
for c in ("attached", "outline_split", "dims_unreliable", "tax_exempt", "has_rules", "corner_or_through", "in_cluster"):   # GeoJSON may hand back "True"/"False"
    pp[c] = pp[c].map(lambda v: None if v is None or (isinstance(v, float) and np.isnan(v)) else str(v) == "True")
pp["geometry"] = pp.geometry.simplify(1.0).to_crs(4326)
def clean(v):
    if isinstance(v, (float, np.floating)):
        return None if np.isnan(v) else round(float(v), 1)
    if isinstance(v, (np.integer,)): return int(v)
    if isinstance(v, (np.bool_,)): return bool(v)
    return v
def rings_of(g):
    if g is None or g.is_empty: return None
    polys = [g] if g.geom_type == "Polygon" else [x for x in getattr(g, "geoms", []) if x.geom_type == "Polygon"]
    return [[[round(a, 6), round(b, 6)] for a, b in p.exterior.coords] for p in polys]
# buildable envelope + principal house outline, drawn only for the looked-up lot
extra = {}
for name, key in (("buildable_envelopes", "e"), ("principal_footprints", "f")):
    g = gpd.read_file(P / f"{name}.geojson").to_crs(CRS)
    g["geometry"] = g.geometry.simplify(0.5).to_crs(4326)
    for pid, geom in zip(g.propid, g.geometry): extra.setdefault(pid, {})[key] = rings_of(geom)
pf = []
for _, r in pp.iterrows():
    rec = {"p": {k: clean(r[k]) for k in keep}, "g": rings_of(r.geometry)}
    for k in ("zone_share", "lot_regularity", "principal_inside_frac"):   # thresholds sit near 0.8-0.95: keep 3 decimals
        if r[k] is not None and not (isinstance(r[k], float) and np.isnan(r[k])): rec["p"][k] = round(float(r[k]), 3)
    rec.update(extra.get(r.propid, {}))
    pf.append(rec)
# Every other lot in town is drawn too (outline only), with the reason it wasn't screened, so no lot on the
# map is simply blank. u = reason code, read by index.html.
allp = gpd.read_file(ROOT / "data/raw/parcels_2025.geojson").to_crs(CRS)
allp = allp[~allp.propid.isin(set(s.propid))].copy()
allp["geometry"] = allp.geometry.buffer(0)
allp = allp[allp.geometry.area > 50]
allp = allp.dissolve(by="propid", as_index=False, aggfunc="first")
allp["wkb"] = allp.geometry.simplify(1.0).apply(lambda g: g.wkb_hex)
allp = allp.drop_duplicates("wkb")            # condo units share one lot outline
zz = gpd.read_file(ROOT / "data/raw/zoning_districts_2026.geojson").to_crs(CRS)[["Zone", "geometry"]]
pt = allp[["geometry"]].copy(); pt["geometry"] = allp.geometry.representative_point()
pt = gpd.sjoin(pt, zz, predicate="within", how="left"); pt = pt[~pt.index.duplicated()]
allp["zone"] = pt.Zone.str.strip()
def reason(r):
    c, q = str(r.property_class or ""), str(r.qualifier or "").upper()
    if c == "2" and q.startswith("C"): return "condo"
    if c == "2": return "small"
    if c == "1": return "vacant"
    if c == "4C": return "apartments"
    if c.startswith("4"): return "commercial"
    if c.startswith("3"): return "farm"
    if c.startswith("15"): return "exempt"
    return "norecord"
allp["u"] = allp.apply(reason, axis=1)
allp["geometry"] = allp.geometry.simplify(1.0).to_crs(4326)
for _, r in allp.iterrows():
    g = rings_of(r.geometry)
    if not g: continue
    pf.append({"p": {"propid": r.propid, "property_location": clean(r.property_location), "zone": clean(r.zone),
                     "u": r.u, "building_description": clean(r.building_description)}, "g": g})
print("outline-only lots:", len(allp), allp.u.value_counts().to_dict())
dump("parcels", pf)
print("parcels:", len(pf))

# ---------------- Zoning Board cases by district and type of relief (for the what-if tool; counts only, no addresses)
zc = pd.read_csv(P / "zba_cases.csv")
zc = zc[zc.residential_bulk.astype(str) == "True"].dropna(subset=["zone"])
TAGS = ["side", "side_combined", "rear", "front", "far", "coverage", "height", "lot_area", "lot_width", "hsr"]
zba = {"years": [int(zc.year.min()), int(zc.year.max())], "by_zone": {}}
for zn, g in zc.groupby("zone"):
    zba["by_zone"][zn] = {"cases": int(len(g)), **{t: int((g[t].astype(str) == "True").sum()) for t in TAGS}}
dump("zba", zba)
print("zba zones:", len(zba["by_zone"]))

# ---------------- rules
rules = pd.read_csv(RULES / "residential_bulk_rules.csv").replace({np.nan: None})
imp = pd.read_csv(RULES / "impervious_coverage_township.csv").replace({np.nan: None})
xr = pd.read_csv(RULES / "cross_cutting_rules.csv").replace({np.nan: None})
dump("rules", {"districts": rules.to_dict("records"), "impervious": imp.to_dict("records"), "cross": xr.to_dict("records")})

# ---------------- zoning outlines (residential districts labelled)
z = gpd.read_file(ROOT / "data/raw/zoning_districts_2026.geojson").to_crs(CRS)
z["Zone"] = z.Zone.str.strip()
z = z.dissolve(by="Zone").reset_index()
z["geometry"] = z.geometry.simplify(8).to_crs(4326)
z = z[["Zone", "ZONING_CAT", "geometry"]]
zj = json.loads(z.to_json())
for f in zj["features"]:
    f["properties"] = {"zone": f["properties"]["Zone"], "cat": (f["properties"]["ZONING_CAT"] or "").title()}
dump("zones", zj)
for f in APP.glob("*.js"): print(f.name, round(f.stat().st_size / 1e6, 2), "MB")
