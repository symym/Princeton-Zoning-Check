"""Step 3a: pick the best house outline for every home we screen.

Three outline sources disagree in places, so for each residential lot we compare:
  osm      OpenStreetMap / Esri Community Maps outlines (from Overture Maps). Mostly hand-traced: best shapes.
  usa      FEMA / ORNL USA Structures. Traced from imagery; decent shapes, sometimes merged.
  ms       Microsoft ML footprints (the original source). Machine-drawn; corners are often rounded or
           wobbly, and attached houses can come out as one blob.
(Overture's copies of Microsoft/Google outlines are skipped: they repeat the ms source.)

For each lot and source we take the principal building: the largest outline of at least 400 sq ft that
lies mostly on the lot. Then:
  - Split merged outlines. An outline with at least 30% and 300 sq ft of its area on neighbouring house lots
    is cut at the lot line (typical for row and twin houses drawn as one building). Smaller spills are
    treated as map offsets and the outline is kept whole.
  - Check plausibility against tax records: footprint x stories should be roughly the assessor living
    area (ratio 0.55 to 2.2 allows for garages, porches and half stories).
  - Choose by source quality (osm > usa > ms) among plausible candidates, else the most plausible one.
  - Confidence:
      high    chosen outline is plausible and a second source agrees (overlap IoU >= 0.6)
      medium  plausible but no second source agrees, or it had to be split at the lot line
      low     implausible size, under 70% on the lot, or sources disagree badly (IoU < 0.35)
    Low-confidence outlines downgrade yard results to "Needs a closer look" in step 3.

Output: data/processed/house_outlines.geojson (one row per lot that has an outline; EPSG:4326) with
propid, source, confidence, split, iou_alt, size_ratio, height_m and notes, plus a summary print.
"""
import pathlib, re, warnings
import numpy as np, pandas as pd, geopandas as gpd
warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data/raw", ROOT / "data/processed"
CRS, MIN_SQFT = 3424, 400
PRIORITY = {"osm": 0, "usa": 1, "ms": 2}

allp = gpd.read_file(RAW / "parcels_2025.geojson").to_crs(CRS)
allp["geometry"] = allp.geometry.buffer(0)
allp = allp.dissolve(by="propid", as_index=False, aggfunc="first")
resi = allp.property_class.isin(["2"]) | allp.property_class.fillna("").str.startswith("15")
cama = gpd.read_file(RAW / "cama_buildings.geojson")
sf = cama[cama.NUMBER_BUILDINGSF > 0].groupby("propid").NUMBER_BUILDINGSF.max()
def stories(d):
    m = re.match(r"^\s*(\d(?:\.\d)?)\s*S", str(d or "")); return float(m.group(1)) if m else np.nan
allp["assessor_sf"] = allp.propid.map(sf)
allp["stories"] = allp.building_description.map(stories)

ms = gpd.read_file(RAW / "ms_building_footprints.geojson").to_crs(CRS)[["height_m", "geometry"]]
ov = gpd.read_file(RAW / "overture_buildings.geojson").to_crs(CRS)
osm = ov[ov.source.isin(["OpenStreetMap", "Esri Community Maps"])].copy()
osm["height_m"] = np.nan   # OSM heights are sparse and often wrong (e.g. 14 m on a one-story house)
us = gpd.read_file(RAW / "usa_structures.geojson").to_crs(CRS)
us["height_m"] = pd.to_numeric(us.HEIGHT, errors="coerce")
SRC = {"osm": osm[["height_m", "geometry"]], "usa": us[["height_m", "geometry"]], "ms": ms}

lots = allp[["propid", "geometry"]].reset_index(drop=True)
lot_is_res = resi.values
for name, b in SRC.items():
    b = b[b.geometry.notna()].copy()
    b["geometry"] = b.geometry.buffer(0)
    b = b[b.geometry.area >= MIN_SQFT].reset_index(drop=True)
    b["bid"] = b.index; b["fa"] = b.geometry.area
    x = gpd.overlay(b[["bid", "geometry"]], lots.reset_index().rename(columns={"index": "lid"})[["lid", "geometry"]],
                    how="intersection", keep_geom_type=True)
    x["a"] = x.geometry.area
    SRC[name] = (b, x)

def iou(a, b):
    if a is None or b is None: return np.nan
    u = a.union(b).area
    return a.intersection(b).area / u if u else np.nan

rows = []
res_lots = allp[(allp.property_class == "2") | allp.property_class.fillna("").str.startswith("15")]
lid_of = {p: i for i, p in enumerate(lots.propid)}
per_src = {}
for name, (b, x) in SRC.items():
    x = x.merge(b[["bid", "fa", "height_m"]], on="bid")
    x["frac"] = x.a / x.fa
    # share of each building lying on *other* residential lots (for splitting merged row houses)
    tot_res = x[x.lid.map(lambda i: lot_is_res[i])].groupby("bid").a.sum()
    x["other_res_frac"] = (x.bid.map(tot_res) - x.a).clip(lower=0) / x.fa
    per_src[name] = (b, {k: g for k, g in x.groupby("lid")})

for _, lot in res_lots.iterrows():
    lid = lid_of[lot.propid]; g = lot.geometry
    cands = []
    for name, (b, x) in per_src.items():
        xs = x.get(lid)
        if xs is None: continue
        xs = xs[xs.a >= MIN_SQFT]
        if not len(xs): continue
        # principal = the building with the most area on this lot
        r = xs.loc[xs.a.idxmax()]
        geom = b.geometry.iloc[int(r.bid)]
        split = False
        spill = r.other_res_frac * r.fa                     # sq ft lying on other house lots
        if r.frac < 0.8 and r.other_res_frac >= 0.3 and spill >= 300:
            geom = geom.intersection(g); split = True      # merged with the neighbour's house: cut at lot line
        elif r.frac < 0.5:
            continue                                        # mostly someone else's building
        area = geom.area
        ratio = np.nan
        if lot.assessor_sf and lot.assessor_sf > 0:
            st = lot.stories if lot.stories and lot.stories > 0 else 1.5
            ratio = area * st / lot.assessor_sf
        plaus = np.isnan(ratio) or 0.55 <= ratio <= 2.2
        cands.append(dict(src=name, geom=geom, split=split, frac=1.0 if split else r.frac, ratio=ratio,
                          plaus=plaus, height_m=r.height_m))
    if not cands: continue
    good = [c for c in cands if c["plaus"] and c["frac"] >= 0.7]
    pick = min(good, key=lambda c: PRIORITY[c["src"]]) if good else \
        min(cands, key=lambda c: abs(np.log(c["ratio"])) if not np.isnan(c["ratio"]) else 9)
    others = [c for c in cands if c is not pick]
    best_iou = max([iou(pick["geom"], c["geom"]) for c in others], default=np.nan)
    if not pick["plaus"] or pick["frac"] < 0.7 or (not np.isnan(best_iou) and best_iou < 0.35):
        conf = "low"
    elif pick["split"] or np.isnan(best_iou) or best_iou < 0.6:
        conf = "medium"
    else:
        conf = "high"
    h = pick["height_m"]
    if not (h and h > 0):   # borrow a height from another source if this one has none
        h = next((c["height_m"] for c in others if c["height_m"] and c["height_m"] > 0), np.nan)
    rows.append(dict(propid=lot.propid, source=pick["src"], confidence=conf, split=pick["split"],
                     iou_alt=None if np.isnan(best_iou) else round(best_iou, 2),
                     size_ratio=None if np.isnan(pick["ratio"]) else round(pick["ratio"], 2),
                     n_sources=len(cands), height_m=h, geometry=pick["geom"]))

out = gpd.GeoDataFrame(rows, geometry="geometry", crs=CRS)
out.to_crs(4326).to_file(OUT / "house_outlines.geojson", driver="GeoJSON")
print("lots with an outline:", len(out), "of", len(res_lots))
print(out.source.value_counts().to_dict()); print(out.confidence.value_counts().to_dict()); print("split:", int(out.split.sum()))
