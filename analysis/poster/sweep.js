// Poster claim: R-6 side yard sweep 5-20 ft (15 -> 11 ft takes the building flag from 29% to 13%). node analysis/poster/sweep.js
const fs = require("fs"), path = require("path"), vm = require("vm");
const A = path.join(__dirname, '..', 'app');
const ctx = { window: {} }; vm.createContext(ctx);
for (const f of ["data/rules.js", "data/parcels.js", "scenario.js"]) vm.runInContext(fs.readFileSync(path.join(A, f), "utf8"), ctx);
const W = ctx.window, R = W.RULES, S = W.Scenario;
const base = R.districts.find(r => r.gis_zone === 'R-6 T' && r.dwelling_type === 'single_family');
console.log(JSON.stringify(base));
const recs = W.PARCELS.filter(r => r.p.has_rules && r.p.zone === 'R-6 T');
const out = [];
for (let sy = 5; sy <= 20; sy += 0.5) {
  const rule = Object.assign({}, base, { min_side_yard_ft: sy });
  let b = 0, sd = 0, n = 0;
  for (const rec of recs) { const o = S.evaluate(rec, rule, base, R.impervious); n++; if (o.building === 'may_conflict') b++; if (o.chk.side === 'may_conflict') sd++; }
  out.push({ sy, n, bld: b / n, side: sd / n, b, sd });
}
console.log(out.filter(o => [8,10,11,12,15].includes(o.sy)));
fs.mkdirSync(path.join(__dirname, 'out'), { recursive: true });
fs.writeFileSync(path.join(__dirname, 'out', 'r6_sweep.json'), JSON.stringify(out));
