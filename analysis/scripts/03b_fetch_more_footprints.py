"""Fetch two more building-outline sources to compare with the Microsoft ML footprints:

1. Overture Maps buildings (release 2026-11-18.0). A conflation of OpenStreetMap (mostly hand-traced),
   Esri Community Maps, Microsoft and Google outlines; each feature lists its source dataset.
2. FEMA / ORNL USA Structures (USA_Structures_View on ArcGIS Online). Outlines traced from imagery,
   with an occupancy class (residential, commercial...) and an outbuilding flag.
Both are clipped to the Princeton boundary and saved to data/raw/.
"""
import json, pathlib, requests
import geopandas as gpd, pandas as pd
from shapely import wkb
ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
town = gpd.read_file(RAW / "municipal_boundary.geojson").to_crs(4326)
poly = town.geometry.union_all(); x0, y0, x1, y1 = poly.bounds

# ---- Overture (pyarrow reads only the row groups whose bounding boxes overlap Princeton)
import pyarrow.fs as pfs, pyarrow.dataset as pds
RELEASE = "2026-11-18.0"
fs = pfs.S3FileSystem(anonymous=True, region="us-west-2")
d = pds.dataset(f"overturemaps-us-west-2/release/{RELEASE}/theme=buildings/type=building/", filesystem=fs, format="parquet")
f = ((pds.field("bbox", "xmin") < x1) & (pds.field("bbox", "xmax") > x0) &
     (pds.field("bbox", "ymin") < y1) & (pds.field("bbox", "ymax") > y0))
t = d.to_table(columns=["id", "height", "num_floors", "subtype", "class", "sources", "geometry"], filter=f).to_pandas()
t["source"] = t.sources.map(lambda s: s[0]["dataset"] if s is not None and len(s) else None)
ov = gpd.GeoDataFrame(t.drop(columns=["sources", "geometry"]), geometry=[wkb.loads(bytes(b)) for b in t.geometry], crs=4326)
ov = ov[ov.representative_point().within(poly)].reset_index(drop=True)
ov.to_file(RAW / "overture_buildings.geojson", driver="GeoJSON")
print("overture", len(ov), ov.source.value_counts().to_dict())

# ---- FEMA USA Structures
U = "https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/USA_Structures_View/FeatureServer/0/query"
feats, off = [], 0
while True:
    r = requests.get(U, params=dict(geometry=f"{x0},{y0},{x1},{y1}", geometryType="esriGeometryEnvelope", inSR=4326,
                     spatialRel="esriSpatialRelIntersects", outFields="BUILD_ID,OCC_CLS,PRIM_OCC,OUTBLDG,HEIGHT,SQFEET,IMAGE_DATE,SOURCE",
                     outSR=4326, f="geojson", resultOffset=off, resultRecordCount=2000), timeout=300).json()
    b = r.get("features", []); feats += b; off += len(b)
    if len(b) < 2000: break
us = gpd.GeoDataFrame.from_features(feats, crs=4326)
us = us[us.representative_point().within(poly)].reset_index(drop=True)
us.to_file(RAW / "usa_structures.geojson", driver="GeoJSON")
print("usa structures", len(us), us.OCC_CLS.value_counts().to_dict())
