"""Step 5b (LLM): extract Zoning Board cases with Claude, as a check on and extension of the rule-based tags.

Two modes:
  agenda   re-tag each case in data/processed/zba_cases.csv from its agenda wording (2020-2026)
           -> data/processed/zba_cases_llm.csv  (same tag columns, scored by 11_validate_zba.py)
  minutes  read the 2017-2020 meeting minutes (narrative, no case list) and pull out every case heard
           -> data/processed/zba_cases_minutes_llm.csv
Never asks for or stores owner/applicant/objector names (privacy).

Needs:  pip install anthropic pydantic    and    export ANTHROPIC_API_KEY=...
Run:    python scripts/10b_llm_extract_zba.py agenda [--limit 10]
        python scripts/10b_llm_extract_zba.py minutes [--limit 3]
Cost guide (Opus 5.5): agenda mode is ~184 short calls; minutes mode is ~61 documents / ~180k tokens of input.
Results are cached per item in data/interim/llm_cache/ so a rerun only sends what is missing.
"""
import argparse, json, pathlib, re, sys
from typing import List, Literal, Optional
import anthropic, pandas as pd
from pydantic import BaseModel, Field

ROOT = pathlib.Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/interim/llm_cache"; CACHE.mkdir(parents=True, exist_ok=True)
MODEL = "claude-opus-5-5"

Issue = Literal["side", "side_combined", "rear", "front", "far", "hsr", "coverage", "height", "lot_area", "lot_width",
                "nbhd_standard", "use", "adu", "accessory", "site_plan", "appeal"]
GUIDE = """Variance issue codes (pick every one the text names; none if the text names no specific rule):
side = minimum/smaller side yard setback; side_combined = combined/aggregate side yards; rear = rear yard setback;
front = front yard setback incl. mean prevailing front setback; far = floor area ratio (incl. NJSA 40:55D-70d(4));
hsr = height-to-setback ratio; coverage = building or impervious coverage; height = building height or stories (d(6));
lot_area = minimum lot area; lot_width = lot width, frontage or depth of the LOT (not motor-court width);
nbhd_standard = neighbourhood design standards: front-facing garage set back from facade, facade/side-wall length,
  motor-court rules, garage width, entrance orientation; use = d(1)/(2)/(3)/(5) use, conditional use, density, two
  principal dwellings; adu = accessory dwelling unit; accessory = accessory structures and site items (detached
  garage, carport, shed, pool, deck, patio, fence, generator, A/C, driveway, parking); site_plan = site plan or
  subdivision; appeal = appeal of zoning officer / interpretation."""

class Case(BaseModel):
    file_no: Optional[str] = Field(description="Board file number such as Z24-450, if given")
    address: Optional[str] = Field(description="Street address of the property, upper case")
    block: Optional[str]; lot: Optional[str]; zone: Optional[str]
    project: str = Field(description="What is being built or changed, in under 15 words, no personal names")
    issues: List[Issue]
    variance_class: List[Literal["c1", "c2", "d"]]
    outcome: Literal["approved", "approved_with_conditions", "denied", "withdrawn", "carried", "not_decided", "unknown"]
    vote: Optional[str] = Field(description="Vote count such as 6-1, if stated")
    reasons: Optional[str] = Field(description="Board's stated reasons or conditions, under 40 words, no personal names")

class CaseList(BaseModel):
    cases: List[Case]

client = anthropic.Anthropic()

def ask(key, system, text, schema):
    f = CACHE / (re.sub(r"[^\w.-]", "_", key) + ".json")
    if f.exists(): return schema.model_validate_json(f.read_text())
    r = client.messages.parse(model=MODEL, max_tokens=16000, system=system,
                              messages=[{"role": "user", "content": text}], output_format=schema)
    if r.stop_reason == "refusal":
        print("refused:", key, file=sys.stderr); return None
    if r.stop_reason == "max_tokens":
        print("truncated:", key, file=sys.stderr); return None
    f.write_text(r.parsed_output.model_dump_json())
    return r.parsed_output

SYS = ("You extract structured data from Princeton, NJ Zoning Board of Adjustment agendas and minutes for a "
       "class project on residential zoning. Extract only what the text states. Never output the names of owners, "
       "applicants, attorneys, objectors or board members.\n" + GUIDE)

def agenda(limit):
    c = pd.read_csv(ROOT / "data/processed/zba_cases.csv")
    rows = []
    for _, r in c.head(limit).iterrows() if limit else c.iterrows():
        if not isinstance(r.description, str): continue
        out = ask("agenda_" + r.case_key, SYS, "Agenda item for one case:\n\n" + r.description, Case)
        if out is None: continue
        d = dict(case_key=r.case_key, **{k: v for k, v in out.model_dump().items() if k != "issues"})
        d.update({t: t in out.issues for t in Issue.__args__})
        rows.append(d)
    pd.DataFrame(rows).to_csv(ROOT / "data/processed/zba_cases_llm.csv", index=False)
    print(len(rows), "cases tagged -> data/processed/zba_cases_llm.csv; now run 11_validate_zba.py")

def minutes(limit):
    files = sorted((ROOT / "data/interim/zba_text").glob("minutes_*.txt"))[: limit or None]
    rows = []
    for f in files:
        txt = f.read_text(errors="replace")
        if len(txt.split()) < 150: continue
        out = ask("minutes_" + f.stem, SYS, "Meeting minutes. List every application the board heard or decided "
                  "(skip minutes approvals and administrative items):\n\n" + txt, CaseList)
        if out is None: continue
        mdate = re.search(r"_(\d{8})-", f.name).group(1)
        for k in out.cases:
            d = dict(source=f.name, meeting=f"{mdate[4:]}-{mdate[:2]}-{mdate[2:4]}", **{a: b for a, b in k.model_dump().items() if a != "issues"})
            d.update({t: t in k.issues for t in Issue.__args__})
            rows.append(d)
        print(f.name, len(out.cases), "cases")
    pd.DataFrame(rows).to_csv(ROOT / "data/processed/zba_cases_minutes_llm.csv", index=False)
    print(len(rows), "cases -> data/processed/zba_cases_minutes_llm.csv")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("mode", choices=["agenda", "minutes"]); ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    agenda(a.limit) if a.mode == "agenda" else minutes(a.limit)
