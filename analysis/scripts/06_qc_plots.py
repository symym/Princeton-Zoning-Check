"""Internal QC: draw a sample of screened parcels with their neighbours and footprints (not for publication)."""
import sys, pathlib, geopandas as gpd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
ROOT = pathlib.Path(__file__).resolve().parents[1]; R = ROOT / "data"
query = sys.argv[1] if len(sys.argv) > 1 else "has_rules"
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 42
out = sys.argv[3] if len(sys.argv) > 3 else str(R / "processed/qc_sample.png")
s = gpd.read_file(R / "processed/screening_parcels.geojson").to_crs(3424).query(query)
allp = gpd.read_file(R / "raw/parcels_2025.geojson").to_crs(3424)
fp = gpd.read_file(R / "raw/ms_building_footprints.geojson").to_crs(3424)
col = {"may_conflict": "#c0392b", "verify": "#d68910", "meets": "#1e8449", "rules_not_available": "#555"}
x = s.sample(min(12, len(s)), random_state=seed)
fig, axs = plt.subplots(3, 4, figsize=(16, 12))
for ax, (i, r) in zip(axs.flat, x.iterrows()):
    b = r.geometry.buffer(50).bounds
    allp.cx[b[0]:b[2], b[1]:b[3]].boundary.plot(ax=ax, color="#999", lw=.5)
    fp.cx[b[0]:b[2], b[1]:b[3]].plot(ax=ax, color="#bbb")
    gpd.GeoSeries([r.geometry]).boundary.plot(ax=ax, color=col[r.overall], lw=2.5)
    ax.set_xlim(b[0], b[2]); ax.set_ylim(b[1], b[3]); ax.set_axis_off()
    cr = r.conflict_rules if isinstance(r.conflict_rules, str) and r.conflict_rules else "-"
    ax.set_title(f"{r.zone} | {r.overall}\nlot {r.lot_area_sqft:,.0f} sf, w {r.lot_width_ft} ft | front {r.front_setback_ft}, "
                 f"side {r.side_min_ft}, rear {r.rear_setback_ft}\nFAR {r.far_pct}% (allowed {r.far_allowed_pct}) | conflicts: {cr}", fontsize=7.5)
for ax in axs.flat[len(x):]: ax.set_axis_off()
plt.suptitle("Sample of screened parcels (internal QC, not for publication)", fontsize=11)
plt.tight_layout(); plt.savefig(out, dpi=80)
