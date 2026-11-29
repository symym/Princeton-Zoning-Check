"""QC picture for step 3a: 12 random screened lots (plus 9 Hilltop Drive) with every outline source drawn,
and the chosen outline in black. Saves data/processed/qc_outlines.png."""
import pathlib, geopandas as gpd, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
ROOT = pathlib.Path(__file__).resolve().parents[1]; RAW, P = ROOT / "data/raw", ROOT / "data/processed"
lots = gpd.read_file(P / "screening_parcels.geojson").to_crs(3424)
ho = gpd.read_file(P / "house_outlines.geojson").to_crs(3424).set_index("propid")
ms = gpd.read_file(RAW / "ms_building_footprints.geojson").to_crs(3424)
ov = gpd.read_file(RAW / "overture_buildings.geojson").to_crs(3424); osm = ov[ov.source == "OpenStreetMap"]
us = gpd.read_file(RAW / "usa_structures.geojson").to_crs(3424)
pick = lots[lots.propid.isin(ho.index)].sample(11, random_state=4)
pick = gpd.GeoDataFrame(list(pick.itertuples(index=False)) + list(lots[lots.property_location == "9 HILLTOP DRIVE"].itertuples(index=False)), columns=lots.columns, crs=3424)
fig, axs = plt.subplots(3, 4, figsize=(16, 12))
for ax, (_, r) in zip(axs.flat, pick.iterrows()):
    box = r.geometry.buffer(40)
    gpd.GeoSeries([r.geometry]).boundary.plot(ax=ax, color="#888", lw=1)
    for src, c in ((ms, "#d9443c"), (us, "#2f9e62"), (osm, "#1f6fd1")):
        s = src[src.intersects(box)]
        if len(s): s.boundary.plot(ax=ax, color=c, lw=1.2)
    h = ho.loc[r.propid]
    gpd.GeoSeries([h.geometry]).boundary.plot(ax=ax, color="k", lw=2.4, alpha=.55)
    x0, y0, x1, y1 = box.bounds; ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect("equal"); ax.axis("off")
    ax.set_title(f"{r.property_location}\nchosen: {h.source}, {h.confidence}{', split' if h.split else ''}", fontsize=9)
fig.suptitle("Grey = lot.  Red = Microsoft, green = USA Structures, blue = OpenStreetMap.  Thick black = chosen outline", fontsize=12)
plt.tight_layout(); plt.savefig(P / "qc_outlines.png", dpi=90)
