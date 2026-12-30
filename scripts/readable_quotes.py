"""Some PDFs store each line's words right to left, so quotes copied from them read backwards.
This puts those quotes into reading order and saves both versions: python scripts/readable_quotes.py RUN DOC_ID [DOC_ID ...]
The website shows the readable version. The stored one stays in the run's own files. Rows from other runs are kept."""
import csv, json, os, re, sys
import pypdfium2
from textmatch import norm, pdf_pages, quote_problem, readable_quote
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, "data", "readable_quotes.csv")
COLS = ["run", "entry_id", "field", "page", "stored_text", "readable_text", "how"]
# Quotes that cover parts of several lines, so sorting alone leaves a gap. Each was copied from the page by reading it.
BY_HAND = {("kao_2018", 40, "43%, taking 2005 as the"): "an improvement of 1 point in the reduction rate over the previous year to 43%, taking 2005 as the",
           ("kao_2019", 53, "the previous year at 24% reduction"): "the per unit reduction rate stayed at the same level as the previous year at 24% reduction."}
def main(run, wanted):
    E = json.load(open(os.path.join(ROOT, "work", "runs", run, "entries.json"))); rows, bad, D, N = [], [], {}, {}
    for e in E:
        d = e["doc_id"]
        if d not in wanted: continue
        if d not in D: f = os.path.join(ROOT, "raw", "reports", e["company_id"], d + ".pdf"); D[d], N[d] = pypdfium2.PdfDocument(f), pdf_pages(f)
        for field, page in (("quote", int(e["page"])), ("result_quote", int(e["result_page"] or 0))):
            q = re.sub(r"\s+", " ", e[field] or "").strip()
            if not page or q in ("", "not found"): continue
            r, how = readable_quote(D[d][page - 1].get_textpage(), q), "sorted"
            if r is None: continue
            r = r.lstrip("•").strip()
            for (doc, p, part), text in BY_HAND.items():
                if doc == d and p == page and part in r: r, how = text, "by hand"
            if quote_problem(r, N[d][page - 1]): bad.append((e["id"], field, page, r))
            rows.append([run, e["id"], field, page, q, r, how])
    old = [r for r in csv.DictReader(open(OUT))] if os.path.exists(OUT) else []
    keep = [[r.get(c, "") for c in COLS] for r in old if not (r["run"] == run and any(r["entry_id"].startswith(d + "-") for d in wanted))]
    with open(OUT, "w", newline="") as f: w = csv.writer(f); w.writerow(COLS); w.writerows(keep + rows)
    print(len(rows), "quotes put into reading order;", len(bad), "still not on the page as one run:"); [print("  ", *b) for b in bad]
if __name__ == "__main__": main(sys.argv[1], set(sys.argv[2:]))
