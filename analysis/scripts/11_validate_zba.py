"""Step 5c: score case tags against a hand-labelled random sample (data/interim/zba_validation_gold.csv,
38 cases drawn with pandas sample(40, random_state=11); 2 cases without text dropped).
Scores the rule-based tags in zba_cases.csv and, if present, the LLM tags in zba_cases_llm.csv."""
import pathlib, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]
gold = pd.read_csv(ROOT / "data/interim/zba_validation_gold.csv").fillna("")
TAGS = ["side", "side_combined", "rear", "front", "far", "hsr", "coverage", "height", "lot_area", "lot_width",
        "nbhd_standard", "use", "adu", "accessory", "site_plan", "appeal"]
def score(pred_file, label):
    p = pd.read_csv(pred_file).set_index("case_key")
    rows, exact = [], 0
    for t in TAGS:
        tp = fp = fn = 0
        for _, g in gold.iterrows():
            gt = t in g.gold_tags.split(";"); pt = bool(p.loc[g.case_key, t]) if g.case_key in p.index else False
            tp += gt and pt; fp += pt and not gt; fn += gt and not pt
        rows.append(dict(method=label, tag=t, support=tp + fn, tp=tp, fp=fp, fn=fn,
                         precision=round(tp / (tp + fp), 2) if tp + fp else None, recall=round(tp / (tp + fn), 2) if tp + fn else None))
    for _, g in gold.iterrows():
        gs = set(filter(None, g.gold_tags.split(";")))
        ps = {t for t in TAGS if g.case_key in p.index and bool(p.loc[g.case_key, t])}
        exact += gs == ps
    df = pd.DataFrame(rows)
    tp, fp, fn = df.tp.sum(), df.fp.sum(), df.fn.sum()
    print(f"{label}: micro precision {tp/(tp+fp):.2f}, recall {tp/(tp+fn):.2f}, exact-match cases {exact}/{len(gold)}")
    return df
out = [score(ROOT / "data/processed/zba_cases.csv", "rules")]
llm = ROOT / "data/processed/zba_cases_llm.csv"
if llm.exists(): out.append(score(llm, "llm"))
res = pd.concat(out); res.to_csv(ROOT / "data/processed/zba_validation.csv", index=False)
print(res[res.method == "rules"].to_string(index=False))
