"""Check that a quote really appears on the cited PDF page.
Usage: python verify_quote.py examples.csv   (columns: id,file,pdf_page,quote)
A quote passes only if every word appears in order on that page, ignoring line breaks,
spacing, letter case, curly/straight quote marks and invisible hyphens. Quotes of 25+ words are rejected."""
import csv, sys, os, pypdfium2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from textmatch import page_text, quote_problem
bad = 0
for r in csv.DictReader(open(sys.argv[1], encoding="utf-8")):
    why = quote_problem(r["quote"], page_text(pypdfium2.PdfDocument(r["file"]), int(r["pdf_page"])))
    bad += bool(why)
    print("FAIL" if why else "PASS", r["id"], f"p.{r['pdf_page']}", f"{len(r['quote'].split())} words", f"{why}: {r['quote']}" if why else "")
print("failures:", bad)
sys.exit(1 if bad else 0)
