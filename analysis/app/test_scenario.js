// node app/test_scenario.js : re-runs every screened home with today's rules and compares with parcels.js
const fs = require("fs"), path = require("path"), vm = require("vm");
const ctx = { window: {} }; vm.createContext(ctx);
for (const f of ["data/rules.js", "data/parcels.js", "scenario.js"]) vm.runInContext(fs.readFileSync(path.join(__dirname, f), "utf8"), ctx);
const W = ctx.window, R = W.RULES, S = W.Scenario;
let n = 0, bad = 0; const byKey = {};
for (const rec of W.PARCELS) {
  const p = rec.p; if (!p.has_rules) continue;
  const rule = R.districts.find(r => r.gis_zone === p.zone && r.dwelling_type === p.dwelling_type);
  if (!rule) continue;
  const out = S.evaluate(rec, rule, rule, R.impervious);
  n++;
  let ok = out.building === p.building_status && out.lot === p.lot_status;
  for (const k in out.chk) if ((p["chk_" + k] || "not_checked") !== out.chk[k]) { ok = false; byKey[k] = (byKey[k] || 0) + 1; }
  if (!ok) bad++;
}
console.log(`${n} homes, ${bad} mismatches`, byKey);
if (process.argv[2] === "dbg") {
  let k = 0;
  for (const rec of W.PARCELS) { const p = rec.p; if (!p.has_rules) continue;
    const rule = R.districts.find(r => r.gis_zone === p.zone && r.dwelling_type === p.dwelling_type); if (!rule) continue;
    const o = S.evaluate(rec, rule, rule, R.impervious);
    for (const key of ["frontage", "lot_width"]) if (o.chk[key] !== (p["chk_" + key] || "not_checked") && k++ < 12)
      console.log(key, o.chk[key], p["chk_" + key], { reg: p.lot_regularity, fr: p.frontage_ft, w: p.lot_width_ft, req: rule.min_lot_width_ft, freq: rule.min_lot_frontage_ft, un: p.dims_unreliable, zs: p.zone_share, cl: p.in_cluster, a: p.lot_area_sqft, side: p.side_min_ft, cov: p.bldg_coverage_pct, att: p.attached, pf: p.principal_fp_sqft, bf: p.bldg_footprint_sqft });
  }
}
