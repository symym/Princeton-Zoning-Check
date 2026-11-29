"""Download Princeton (PCL_MUN 1114) parcels + MOD-IV tax attributes from the NJGIN
Parcels_Composite_NJ_WM feature service. Owner name/mailing address and sale/tax fields are dropped.
Optional: a cross-check source only; no later step reads this file."""
import json, requests, pathlib
URL = "https://services2.arcgis.com/XVOqAjTOJ5P6ngMu/ArcGIS/rest/services/Parcels_Composite_NJ_WM/FeatureServer/0/query"
DROP = {"OWNER_NAME", "ST_ADDRESS", "CITY_STATE", "ZIP_CODE", "ZIP5", "ZIP_PLUS4", "DEED_BOOK", "DEED_PAGE",
        "DEED_DATE", "SALE_PRICE", "SALES_CODE", "LAND_VAL", "IMPRVT_VAL", "NET_VALUE", "LAST_YR_TX"}  # sale/tax amounts: unused
out = pathlib.Path(__file__).resolve().parents[1] / "data/raw/princeton_parcels_modiv.geojson"
feats, offset = [], 0
while True:
    r = requests.get(URL, params=dict(where="PCL_MUN='1114'", outFields="*", outSR=4326, f="geojson",
                                      resultOffset=offset, resultRecordCount=2000, orderByFields="OBJECTID"), timeout=120)
    batch = r.json()["features"]
    if not batch: break
    for f in batch:
        for k in DROP: f["properties"].pop(k, None)
    feats += batch; offset += len(batch); print(offset)
json.dump({"type": "FeatureCollection", "features": feats}, open(out, "w"))
print("saved", len(feats), out)
