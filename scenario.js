/* What-if engine: re-runs the screening checks of scripts/05_screen_parcels.py in the browser, for any set
   of district rules. Measured values come from parcels.js; only the requirements change.
   Keep the tolerances and downgrade rules in step with 05_screen_parcels.py (validated by test_scenario.js). */
(function (root) {
  const TOL_SETBACK_FT = 3.0, TOL_AREA = 0.03, TOL_DIM = 0.05, TOL_FAR = 0.10;
  const LOT = ["lot_area", "lot_width", "lot_depth", "frontage"];
  const BLD = ["front", "side", "side_combined", "rear", "far", "coverage", "height"];
  const YARDS = ["front", "side", "side_combined", "rear"];
  const nil = v => v === null || v === undefined || (typeof v === "number" && Number.isNaN(v));

  function status(value, required, tol, higherIsOk = true) {
    if (nil(value) || nil(required)) return "not_checked";
    const m = higherIsOk ? value - required : required - value;
    return m >= tol ? "meets" : (m <= -tol ? "may_conflict" : "verify");
  }
  function group(chk, keys) {
    const v = new Set(keys.map(k => chk[k]).filter(x => !nil(x)));
    return v.has("may_conflict") ? "may_conflict" : v.has("verify") ? "verify" : v.has("meets") ? "meets" : "not_checked";
  }

  // rule: one row of RULES.districts (possibly edited). impScale: RULES.impervious. base: the unedited row.
  function evaluate(rec, rule, base, impScale, coverageDelta = 0) {
    const p = rec.p, c = {};
    const req = rule.min_lot_area_sqft;
    c.lot_area = status(p.lot_area_sqft, req, TOL_AREA * req);
    const unreliable = p.dims_unreliable === undefined ? ((p.lot_regularity !== null && p.lot_regularity < 0.8) || !(p.frontage_ft > 0)) : p.dims_unreliable;
    for (const [k, val, r] of [["lot_width", p.lot_width_ft, rule.min_lot_width_ft], ["lot_depth", p.lot_depth_ft, rule.min_lot_depth_ft],
                               ["frontage", p.frontage_ft, rule.min_lot_frontage_ft]]) {
      let s = nil(r) ? "not_checked" : status(val, r, TOL_DIM * r);
      if (unreliable && s !== "not_checked") s = "verify";
      c[k] = s;
    }
    c.front = status(p.front_setback_ft, rule.min_front_yard_ft, TOL_SETBACK_FT);
    if (c.front === "may_conflict" && rule.front_yard_mean_prevailing) c.front = "verify";
    c.side = status(p.side_min_ft, rule.min_side_yard_ft, TOL_SETBACK_FT);
    c.side_combined = nil(rule.min_combined_side_ft) ? "not_checked" : status(p.side_combined_ft, rule.min_combined_side_ft, TOL_SETBACK_FT);
    c.rear = status(p.rear_setback_ft, rule.min_rear_yard_ft, TOL_SETBACK_FT);
    if (p.corner_or_through) for (const k of YARDS) if (c[k] === "may_conflict") c[k] = "verify";
    const tinyVals = [p.front_setback_ft, p.side_min_ft, p.rear_setback_ft].filter(v => !nil(v));
    const tiny = (tinyVals.length ? Math.min(...tinyVals) : 99) < 1.0;
    if (p.outline_confidence === "low") for (const k of YARDS) if (c[k] === "may_conflict" || c[k] === "meets") c[k] = "verify";
    if (p.outline_split && (nil(p.side_min_ft) ? 99 : p.side_min_ft) < 1.0 && c.side === "may_conflict") c.side = "verify";
    if ((nil(p.principal_inside_frac) ? 1 : p.principal_inside_frac) < 0.95 || tiny)
      for (const k of YARDS) if (c[k] === "may_conflict") c[k] = "verify";
    // FAR: the proportional bonus on undersized single-family lots is kept as a ratio to the district maximum
    let farAllowed = null;
    if (!nil(rule.max_far_pct)) {
      farAllowed = rule.max_far_pct;
      if (p.lot_area_sqft < req && rule.dwelling_type === "single_family") farAllowed *= 1 + (req - p.lot_area_sqft) / req;
      c.far = status(p.far_pct, farAllowed, TOL_FAR * farAllowed, false);
    } else c.far = "not_checked";
    // coverage
    const cov = p.bldg_coverage_pct, hasBldg = !nil(p.principal_fp_sqft) || p.bldg_footprint_sqft > 0;
    let lim = null;
    if (rule.impervious_coverage_rule) {
      const acres = p.lot_area_sqft / 43560;
      const row = impScale.filter(r => r.min_acres_incl <= acres).sort((a, b) => a.min_acres_incl - b.min_acres_incl).pop();
      lim = row.max_impervious_pct + coverageDelta;
      c.coverage = hasBldg ? (cov > lim + 2 ? "may_conflict" : cov > 0.6 * lim ? "verify" : "meets") : "not_checked";
    } else if (!nil(rule.max_bldg_coverage_pct)) {
      lim = rule.max_bldg_coverage_pct + coverageDelta;
      c.coverage = hasBldg ? status(cov, lim, 2, false) : "not_checked";
    } else c.coverage = "not_checked";
    if (p.attached && p.lot_area_sqft < 4000 && c.coverage === "may_conflict") c.coverage = "verify";
    // height
    const h = p.height_est_ft, hmax = rule.max_height_ft;
    c.height = nil(hmax) || nil(h) ? "not_checked" : (h <= hmax - 8 ? "meets" : "verify");
    if (!nil(rule.max_stories) && !nil(p.stories_assessor) && p.stories_assessor > rule.max_stories) c.height = "may_conflict";
    // split-zoned lots and cluster subdivisions: nothing can be a firm conflict
    if ((!nil(p.zone_share) && p.zone_share < 0.9) || p.in_cluster) for (const k in c) if (c[k] === "may_conflict") c[k] = "verify";
    return { chk: c, lot: group(c, LOT), building: group(c, BLD), farAllowed, covLimit: lim };
  }
  root.Scenario = { evaluate, status, LOT, BLD };
})(typeof window !== "undefined" ? window : globalThis);
