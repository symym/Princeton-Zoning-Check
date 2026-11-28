"""Compare regenerated website data with the committed copy, allowing for floating-point noise.

Different machines (CPU, GEOS build) can round simplified coordinates differently in the last digits,
and polygon operations (lot minus required yards) can leave a different tiny sliver, so a byte-for-byte
comparison is too strict. This parses both files and compares every value:
- results and attributes (everything outside geometry): strings, booleans and structure must match
  exactly; numbers within 1e-6 relative or 1e-7 absolute. Any difference fails.
- map geometry (keys g = lot outline, e = buildable area, f = house outline, geometry): differences are
  counted and reported, but do not fail, because they do not change any result.
Usage: python scripts/15_compare_site_data.py OLD.js NEW.js  (exit 1 if they differ)"""
import json, math, sys

def close(a, b):
    """Geometry equal within float noise (same structure, coordinates within 1e-7)."""
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)): return math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-7)
    if isinstance(a, dict) and isinstance(b, dict): return a.keys() == b.keys() and all(close(a[k], b[k]) for k in a)
    return a == b

def load(p):
    return json.loads(open(p).read().split("=", 1)[1].strip().rstrip(";"))

GEOM = {"g", "e", "f", "geometry"}
diffs, geo, worst = [], set(), 0.0
def cmp(a, b, path, in_geom=False):
    global worst
    if in_geom:
        if json.dumps(a) != json.dumps(b) and not close(a, b): geo.add(path)
        return
    if isinstance(a, bool) or isinstance(b, bool) or not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        if type(a) != type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
            diffs.append(f"{path}: type {type(a).__name__} vs {type(b).__name__}"); return
        if isinstance(a, dict):
            if a.keys() != b.keys(): diffs.append(f"{path}: keys differ"); return
            for k in a: cmp(a[k], b[k], f"{path}.{k}", k in GEOM)
        elif isinstance(a, list):
            if len(a) != len(b): diffs.append(f"{path}: length {len(a)} vs {len(b)}"); return
            for i, (x, y) in enumerate(zip(a, b)): cmp(x, y, f"{path}[{i}]")
        elif a != b: diffs.append(f"{path}: {a!r} vs {b!r}")
        return
    d = abs(a - b); worst = max(worst, d)
    if not math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-7): diffs.append(f"{path}: {a} vs {b}")

cmp(load(sys.argv[1]), load(sys.argv[2]), "$")
print(f"{sys.argv[2]}: {len(diffs)} result differences; {len(geo)} map shapes differ beyond float noise"
      f" (largest numeric difference outside geometry {worst:.2g})")
for g in sorted(geo)[:5]: print("   shape:", g)
for d in diffs[:10]: print("  ", d)
sys.exit(1 if diffs else 0)
