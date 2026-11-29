"""Step 5a-0: convert the Zoning Board PDFs from 08_fetch_zba.py to text with poppler's pdftotext -layout.
Input : data/raw/zba/*.pdf      Output: data/interim/zba_text/<same name>.txt
The 2017-2019 agendas are image scans, so their text is nearly empty (no OCR); 09 skips them."""
import pathlib, shutil, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC, OUT = ROOT / "data/raw/zba", ROOT / "data/interim/zba_text"
if not shutil.which("pdftotext"): sys.exit("pdftotext not found: install poppler (conda install poppler / apt install poppler-utils / brew install poppler)")
OUT.mkdir(parents=True, exist_ok=True)
pdfs = sorted(SRC.glob("*.pdf"))
for p in pdfs: subprocess.run(["pdftotext", "-layout", str(p), str(OUT / (p.stem + ".txt"))], check=True)
print(len(pdfs), "PDFs converted to", OUT.relative_to(ROOT))
