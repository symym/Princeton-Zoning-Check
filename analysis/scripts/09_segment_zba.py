"""Step 5a: split Zoning Board agendas into one text block per case item.

Each agenda lists numbered items under RESOLUTIONS (decisions memorialised, usually with an outcome line)
and APPLICATIONS (hearings). We cut the text at numbered items that mention a Block/Lot, keep the
section, meeting date and source file, pull out obvious fields with regex (address, block, lot, zone,
file number, outcome) and strip lines that only name owners/applicants (privacy).
Output: data/interim/zba_case_blocks.csv
"""
import re, pathlib, datetime as dt
import pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]
TXT, OUT = ROOT / "data/interim/zba_text", ROOT / "data/interim"
man = pd.read_csv(ROOT / "data/raw/zba/manifest.csv")

SECTION = re.compile(r"^\s*(?:\d+[\.\)]|[IVX]+\.)?\s*(RESOLUTIONS?|APPLICATIONS?|NEW BUSINESS|OLD BUSINESS|CARRIED|ADJOURN\w*|MINUTES|"
                     r"ADMINISTRATIVE MATTERS|DISCUSSION|OTHER BUSINESS|PUBLIC COMMENT|CORRESPONDENCE)\b", re.I)
ITEM = re.compile(r"^\s*(?:\d{1,2}|[a-z])[\).]\s+(.*)$")
FILE_NO = re.compile(r"\b(Z\s?\d{2}\s?-\s?\d{2,4}|ZB\s?\d{2}-\d{2,4}|\d{2}-\d{3})\b")
OUTCOME = re.compile(r"\b(approved(?: with conditions)?|denied|withdrawn|dismissed|carried|adjourned|postponed|tabled|granted)\b", re.I)
NAME_LINE = re.compile(r"(owner|applicant|purchaser|c/o|llc\b|trust\b|esq\.?)", re.I)
BLOCKLOT = re.compile(r"Block\s*([\d.]+)\s*,?\s*;?\s*Lots?\s*([\d.]+(?:\s*(?:&|and|,)\s*[\d.]+)*)", re.I)
ZONE = re.compile(r"\b(R\s?-?\s?\d[A]?\s?-?\s?[BT]|R-?[AB]\s?-?T|R-?[AB]|RB|RO|E-?\d\s?-?\s?[BT]?|CB|SB|NB|MRRO|MX|AH-?\d*|R-?M|R-?H|R-?T|POR|SC|B-?\d\s?-?\s?T?|OR-?\d|S-?\d)\s*-?\s*(?:Zone|zone|District)?\b")
NOISE = re.compile(r"^(page \d+|princeton zoning board.*|regular meeting.*|special meeting.*|princetonnj\.gov)$", re.I)
STOP = re.compile(r"^(a copy of this notice|adequate notice|\d+[\.\)]\s*adjou?rn)", re.I)
ROLE = re.compile(r"^.*?\b(?:owners?|applicants?|contract purchasers?|purchasers?)\b(?:\s*(?:/|and|&)\s*(?:owners?|applicants?))*\s*[:,;\-–]?\s*", re.I)

def meeting_date(s):
    for fmt in ("%B %d, %Y", "%b %d, %Y"):
        try: return dt.datetime.strptime(s.strip(), fmt).date()
        except ValueError: pass
    return None

rows = []
for _, m in man.iterrows():
    if not isinstance(m.agenda_file, str): continue
    f = TXT / m.agenda_file.replace(".pdf", ".txt")
    if not f.exists(): continue
    lines = [l.rstrip() for l in f.read_text(errors="replace").splitlines()]
    section, cur = None, None
    def flush():
        if cur and re.search(r"\bBlock\b", " ".join(cur["lines"]), re.I):
            rows.append(cur)
    for l in lines:
        s = l.strip()
        if not s or NOISE.match(s): continue
        if STOP.match(s):
            flush(); cur = None; continue
        sm = SECTION.match(s)
        if sm and len(s) < 60:
            flush(); cur = None
            w = sm.group(1).upper()
            section = "resolution" if w.startswith("RESOLUTION") else "application" if w.startswith("APPLICATION") or w in ("NEW BUSINESS", "OLD BUSINESS", "CARRIED") else "other"
            continue
        im = ITEM.match(l)
        if im and (re.search(r"\d", im.group(1)[:8]) or "block" in s.lower() or re.match(r"(application|appeal|request)\b", im.group(1), re.I)):
            flush()
            cur = dict(meeting_date=meeting_date(m.date), year=m.year, source=m.agenda_file, section=section or "unknown", lines=[im.group(1).strip()])
            continue
        if cur is not None: cur["lines"].append(s)
    flush()

out = []
for r in rows:
    text = " ".join(r["lines"])
    head = r["lines"][0]
    addr = re.split(r"[,;]\s*(?:Princeton|Block)|,?\s*Block", head, maxsplit=1, flags=re.I)[0].strip(" ,;")
    bl = BLOCKLOT.search(text)
    zn = ZONE.search(head) or ZONE.search(text)
    fn = FILE_NO.search(text)
    oc = None
    for l in reversed(r["lines"][-3:]):
        mm = OUTCOME.search(l)
        if mm and len(l) < 80: oc = mm.group(1).lower(); break
    # drop owner/applicant lines; where a name line also carries the request, keep only the text after the role word
    clean = []
    for l in r["lines"][1:]:
        if not NAME_LINE.search(l): clean.append(l)
        elif re.search(r"variance|setback|FAR|yard|height|coverage", l, re.I):
            clean.append(ROLE.sub("", l) if ROLE.match(l) else l)
    out.append(dict(meeting_date=r["meeting_date"], year=r["year"], source=r["source"], section=r["section"],
                    address=addr.upper(), block=bl.group(1) if bl else None, lot=bl.group(2) if bl else None,
                    zone_text=zn.group(0).strip() if zn else None,
                    file_no=re.sub(r"\s", "", fn.group(1)).upper() if fn else None, outcome_text=oc,
                    description=" ".join(clean)[:1500]))
df = pd.DataFrame(out)
df.to_csv(OUT / "zba_case_blocks.csv", index=False)
print(len(df), "case blocks;", df.file_no.notna().sum(), "with file no;", df.section.value_counts().to_dict())
print("unique cases (file no or address):", df.assign(k=df.file_no.fillna(df.address)).k.nunique())
