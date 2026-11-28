"""Download Microsoft Global ML Building Footprints (2026-02 release, quadkey 032010103)
and clip to the Princeton municipal boundary. Keeps the model's height estimate (m)."""
import gzip, json, pathlib, requests, io
import geopandas as gpd
from shapely.geometry import shape
ROOT = pathlib.Path(__file__).resolve().parents[1]
URL = ("https://minedbuildings.z5.web.core.windows.net/global-buildings/2026-02-03/global-buildings.geojsonl/"
       "RegionName=UnitedStates/quadkey=032010103/part-00152-4feead82-d499-422b-94cb-c036c212127a.c000.csv.gz")
boundary = gpd.read_file(ROOT / "data/raw/municipal_boundary.geojson").to_crs(4326)
poly = boundary.geometry.union_all(); minx, miny, maxx, maxy = poly.bounds
raw = gzip.decompress(requests.get(URL, timeout=600).content).decode()
rows = []
for line in raw.splitlines():
    f = json.loads(line); g = shape(f["geometry"]); x, y = g.centroid.x, g.centroid.y
    if minx <= x <= maxx and miny <= y <= maxy:
        rows.append({"height_m": f["properties"].get("height"), "geometry": g})
gdf = gpd.GeoDataFrame(rows, crs=4326)
gdf = gdf[gdf.centroid.within(poly)].reset_index(drop=True)
gdf.to_file(ROOT / "data/raw/ms_building_footprints.geojson", driver="GeoJSON")
print("saved", len(gdf))
