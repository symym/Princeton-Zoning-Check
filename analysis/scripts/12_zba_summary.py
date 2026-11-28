"""Step 5d: summary tables + one figure comparing what applicants ask the Zoning Board for with what the screening flags.
Output: data/processed/zba_by_district.csv, data/processed/zba_vs_screening_rates.csv, data/processed/zba_issues.png"""
import pathlib, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
ROOT = pathlib.Path(__file__).resolve().parents[1]; P = ROOT / "data/processed"
c = pd.read_csv(P / "zba_cases.csv"); s = pd.read_csv(P / "screening_parcels.csv")
s = s[s.has_rules == True]
res = c[c.residential_bulk | c.nbhd_standard | c.adu | (c.accessory & ~c.use & ~c.site_plan)]

# share of residential ZBA cases asking for each rule vs share of screened homes where the screening flags it
RULES = [("side", "Side yard"), ("side_combined", "Combined side yards"), ("rear", "Rear yard"), ("front", "Front yard"),
         ("far", "Floor area ratio"), ("coverage", "Coverage"), ("lot_area", "Lot area"), ("lot_width", "Lot width/frontage"),
         ("hsr", "Height-to-setback ratio"), ("nbhd_standard", "Garage/facade standards"), ("height", "Height")]
rows = []
for k, lab in RULES:
    ck = "chk_" + k
    rows.append(dict(rule=k, label=lab, zba_share=res[k].mean(), zba_cases=int(res[k].sum()),
                     screen_share=(s[ck] == "may_conflict").mean() if ck in s and k != "height" else None))
t = pd.DataFrame(rows); t.to_csv(P / "zba_vs_screening_rates.csv", index=False)

# district: residential cases per 1,000 screened homes vs share with a building conflict
d = res.groupby("zone").size().rename("zba_cases").to_frame()
d = d.join(s.groupby("zone").agg(homes=("propid", "size"), bld_conflict=("building_status", lambda x: (x == "may_conflict").mean())), how="right").fillna({"zba_cases": 0})
d["cases_per_1000"] = (1000 * d.zba_cases / d.homes).round(1); d["bld_conflict"] = d.bld_conflict.round(3)
d.sort_values("cases_per_1000", ascending=False).to_csv(P / "zba_by_district.csv")
print(t.to_string(index=False)); print(d.sort_values("cases_per_1000", ascending=False).to_string())
print("rank corr (district):", d[d.homes >= 50][["cases_per_1000", "bld_conflict"]].corr("spearman").iloc[0, 1].round(2))

# figure: paired horizontal bars
t = t.iloc[::-1]
fig, ax = plt.subplots(figsize=(7.5, 5.2), dpi=200)
y = range(len(t)); h = 0.38
ax.barh([i + h / 2 + 0.02 for i in y], t.zba_share * 100, h, color="#257de0", label=f"Zoning Board cases asking for relief (n={len(res)})")
ax.barh([i - h / 2 - 0.02 for i in y], t.screen_share.fillna(0) * 100, h, color="#f47230", label=f"Screened homes flagged 'may conflict' (n={len(s):,})")
for i, r in zip(y, t.itertuples()):
    ax.text(r.zba_share * 100 + 0.6, i + h / 2 + 0.02, f"{r.zba_share*100:.0f}%", va="center", fontsize=7.5, color="#191919")
    ax.text((0 if pd.isna(r.screen_share) else r.screen_share) * 100 + 0.6, i - h / 2 - 0.02, ("not flagged by design" if r.rule == "height" else "not screened") if pd.isna(r.screen_share) else f"{r.screen_share*100:.0f}%",
            va="center", fontsize=7.5, color="#666666")
ax.set_yticks(list(y)); ax.set_yticklabels(t.label, fontsize=8.5); ax.set_xlabel("Share (%)", fontsize=8.5, color="#666666")
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
ax.spines["left"].set_color("#cccccc"); ax.spines["bottom"].set_color("#cccccc"); ax.tick_params(colors="#666666", labelsize=8)
ax.grid(axis="x", color="#eeeeee"); ax.set_axisbelow(True)
ax.legend(loc="lower right", fontsize=7.5, frameon=False)
ax.set_title("What residents ask the Zoning Board for vs. what the screening flags\nPrinceton residential cases, 2020–2026", fontsize=10, loc="left", color="#191919")
fig.tight_layout(); fig.savefig(P / "zba_issues.png"); print("saved zba_issues.png")
