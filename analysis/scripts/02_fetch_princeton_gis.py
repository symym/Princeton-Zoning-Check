"""Download Princeton NJ municipal GIS layers (services5.arcgis.com/YDej7f2G8aXR0FNl).
Owner names / mailing addresses / tax-deduction fields are dropped before saving, and so are sale, assessment
and tax amounts, which the analysis does not use."""
import json, requests, pathlib, re
B = "https://services5.arcgis.com/YDej7f2G8aXR0FNl/arcgis/rest/services"
RAW = pathlib.Path(__file__).resolve().parents[1] / "data/raw"
LAYERS = {
    "zoning_districts_2026": "2026_Zoning_Update_Draft_For_Review/FeatureServer/0",
    "zoning_districts_with_links": "Zoning_Districts_with_Links/FeatureServer/0",
    "zoning_overlays": "ZoningOverlays/FeatureServer/0",
    "cluster_developments": "Cluster_Development_Boundaries/FeatureServer/0",
    "municipal_boundary": "Municipal_Boundary/FeatureServer/0",
    "parcels_2025": "Princeton_NJ_Parcels_2025/FeatureServer/0",
    "cama_buildings": "PowerCAMA_PBT/FeatureServer/0",
}
PRIVATE = re.compile(r"owner|mailing|deduction|mortgage|billing|exempt_owner|deed_book|deed_page|"
                     r"sale|deed_date|transaction|tax_account|_value$|net_tax|limited_exemption|special_tax|sr1a", re.I)

def fetch(path):
    feats, off = [], 0
    while True:
        r = requests.get(f"{B}/{path}/query", params=dict(where="1=1", outFields="*", outSR=4326, f="geojson",
                         resultOffset=off, resultRecordCount=1000, orderByFields="OBJECTID"), timeout=180).json()
        batch = r.get("features", [])
        feats += batch; off += len(batch)
        if not batch or not r.get("properties", {}).get("exceededTransferLimit") and len(batch) < 1000: break
    for f in feats:
        f["properties"] = {k: v for k, v in f["properties"].items() if not PRIVATE.search(k)}
    return feats

for name, path in LAYERS.items():
    feats = fetch(path)
    json.dump({"type": "FeatureCollection", "features": feats}, open(RAW / f"{name}.geojson", "w"))
    print(name, len(feats))
