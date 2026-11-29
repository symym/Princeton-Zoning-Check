"""Download Princeton Zoning Board of Adjustment agendas and minutes (PDF) from the town's
CivicPlus Agenda Center (category 4), 2017 to present, plus a manifest CSV."""
import re, csv, time, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]; OUT = ROOT / "data/raw/zba"; OUT.mkdir(parents=True, exist_ok=True)
BASE = "https://www.princetonnj.gov"
import subprocess, urllib.parse
class R:  # minimal response object
    def __init__(self, content): self.content = content; self.text = content.decode("utf-8", "replace"); self.ok = bool(content)
def get(url, params=None):
    """curl with retries (the town site resets some non-curl TLS clients)."""
    if params: url += "?" + urllib.parse.urlencode(params)
    for i in range(6):
        p = subprocess.run(["curl", "-sS", "-L", "-m", "120", url], capture_output=True)
        if p.returncode == 0 and p.stdout: return R(p.stdout)
        time.sleep(2 * (i + 1))
    return R(b"")
rows = []
for year in range(2017, 2027):
    html = get(f"{BASE}/AgendaCenter/UpdateCategoryList", params=dict(year=year, catID=4, startDate="", endDate="",
                        term="", prevVersionScreen="false")).text
    # each meeting row: <tr ...> ... aria-label="Agenda for <date>" ... href=".../Agenda/_MMDDYYYY-ID" ... Minutes link optional
    for tr in re.findall(r"<tr[^>]*catAgendaRow[^>]*>(.*?)</tr>", html, re.S):
        date = re.search(r'aria-label="Agenda for ([^"]+)"', tr)
        title = re.search(r'<p>\s*<a[^>]*>([^<]+)</a>', tr) or re.search(r'aria-label="[^"]*?, \d{4}, ([^"]+?)\. Agenda"', tr)
        ag = re.search(r'href="(/AgendaCenter/ViewFile/Agenda/_[^"?]+)"', tr)
        mn = re.search(r'href="(/AgendaCenter/ViewFile/Minutes/_[^"?]+)"', tr)
        rows.append(dict(year=year, date=date.group(1) if date else "", title=(title.group(1).strip() if title else ""),
                         agenda=ag.group(1) if ag else "", minutes=mn.group(1) if mn else ""))
print(len(rows), "meetings;", sum(bool(r["minutes"]) for r in rows), "with minutes")
for r in rows:
    for kind in ("agenda", "minutes"):
        if not r[kind]: continue
        f = OUT / f"{kind}{r[kind].split('/')[-1]}.pdf"
        r[kind + "_file"] = f.name
        if f.exists() and f.stat().st_size > 1000: continue
        resp = get(BASE + r[kind])
        if resp.ok and resp.content[:4] == b"%PDF": f.write_bytes(resp.content)
        else: r[kind + "_file"] = ""
        time.sleep(0.3)
with open(OUT / "manifest.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["year", "date", "title", "agenda", "minutes", "agenda_file", "minutes_file"])
    w.writeheader(); w.writerows(rows)
print("done")
