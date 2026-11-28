"""Compare regenerated website data with the committed copy, allowing for floating-point noise.

Different machines (CPU, GEOS build) can round simplified coordinates differently in the last digits,
so a byte-for-byte comparison is too strict. This parses both files and compares every value:
strings, booleans and structure must match exactly; numbers must agree within 1e-6 (relative) or
1e-7 (absolute, about 1 cm in degrees).
Usage: python scripts/15_compare_site_data.py OLD.js NEW.js  (exit 1 if they differ)"""
import json, math, sys

def load(p):
    return json.loads(open(p).read().split("=", 1)[1].strip().rstrip(";"))

diffs, worst = [], 0.0
def cmp(a, b, path):
    global worst
    if isinstance(a, bool) or isinstance(b, bool) or not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        if type(a) != type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
            diffs.append(f"{path}: type {type(a).__name__} vs {type(b).__name__}"); return
        if isinstance(a, dict):
            if a.keys() != b.keys(): diffs.append(f"{path}: keys differ"); return
            for k in a: cmp(a[k], b[k], f"{path}.{k}")
        elif isinstance(a, list):
            if len(a) != len(b): diffs.append(f"{path}: length {len(a)} vs {len(b)}"); return
            for i, (x, y) in enumerate(zip(a, b)): cmp(x, y, f"{path}[{i}]")
        elif a != b: diffs.append(f"{path}: {a!r} vs {b!r}")
        return
    d = abs(a - b); worst = max(worst, d)
    if not math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-7): diffs.append(f"{path}: {a} vs {b}")

cmp(load(sys.argv[1]), load(sys.argv[2]), "$")
print(f"{sys.argv[2]}: {len(diffs)} differences beyond tolerance (largest numeric difference {worst:.2g})")
for d in diffs[:10]: print("  ", d)
sys.exit(1 if diffs else 0)
