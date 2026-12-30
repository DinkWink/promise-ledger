"""Download the reports listed in data/report_links.csv and record each file in data/documents.csv.
Columns in: doc_id,company_id,company,year_covered,published,title,kind,url
One request at a time per website with a pause between them; different sites run side by side. Safe to run again.
A report that blocks scripts can be saved by a person in a normal browser as raw/by_hand/<doc_id>.pdf; this script then records it."""
import csv, datetime, hashlib, os, sys, time, collections, urllib.parse, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import polite_get, robots
from textmatch import pdf_length
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, "data", "documents.csv")
COLS = "doc_id company_id company year_covered published title kind url final_url retrieved saved_by pages bytes sha256 file result".split()
def load(p): return list(csv.DictReader(open(p, encoding="utf-8"))) if os.path.exists(p) else []
def by_hand(r):
    rel = f"raw/by_hand/{r['doc_id']}.pdf"; path = os.path.join(ROOT, rel); data = open(path, "rb").read()
    ok = data[:1024].lstrip()[:5] == b"%PDF-"
    return dict(r, retrieved=datetime.date.fromtimestamp(os.path.getmtime(path)).isoformat(), saved_by="person", bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                pages=pdf_length(path) if ok else "", file=rel if ok else "", result="ok" if ok else "the file saved by hand is not a PDF")
def site(rows):
    out = []
    for r in rows:
        rel = f"raw/reports/{r['company_id']}/{r['doc_id']}.pdf"; rec = polite_get.get(r["url"], os.path.join(ROOT, rel))
        out.append(dict(r, **{k: rec.get(k, "") for k in ("final_url", "retrieved", "pages", "bytes", "sha256", "result")}, saved_by="script" if rec["result"] == "ok" else "", file=rel if rec["result"] == "ok" else ""))
        print(f"{r['doc_id']:28s} {rec.get('pages', ''):>4} pages  {rec['result']}", flush=True)
        try: wait = robots.check(r["url"])[1]
        except Exception: wait = 0
        time.sleep(max(4, min(wait, 30)))
    return out
if __name__ == "__main__":
    links = load(os.path.join(ROOT, "data", "report_links.csv")); done = {r["doc_id"]: r for r in load(OUT) if r["result"] == "ok" and os.path.exists(os.path.join(ROOT, r["file"]))}
    only = set(sys.argv[1:]); todo = collections.defaultdict(list)
    for r in links:
        if r["doc_id"] not in done and (not only or r["company_id"] in only): todo[urllib.parse.urlsplit(r["url"]).netloc].append(r)
    new = {}
    for site_name, rows in list(todo.items()):
        for r in [r for r in rows if os.path.exists(os.path.join(ROOT, "raw", "by_hand", r["doc_id"] + ".pdf"))]: rows.remove(r); new[r["doc_id"]] = by_hand(r); print(r["doc_id"], "saved by hand:", new[r["doc_id"]]["result"])
    with cf.ThreadPoolExecutor(6) as ex:
        for rows in ex.map(site, [x for x in todo.values() if x]): new.update({r["doc_id"]: r for r in rows})
    old = {r["doc_id"]: r for r in load(OUT)}; merged = {}
    for r in links:                                                          # the list is the authority: labels follow it, and rows no longer on it go
        rec = {"result": "not tried yet", **old.get(r["doc_id"], {}), **new.get(r["doc_id"], {}), **r}
        if rec["result"] == "ok" and not rec.get("saved_by"): rec["saved_by"] = "script"
        merged[r["doc_id"]] = rec
    w = csv.DictWriter(open(OUT, "w", newline="", encoding="utf-8"), COLS, extrasaction="ignore"); w.writeheader()
    w.writerows(merged[k] for k in sorted(merged)); ok = [r for r in merged.values() if r["result"] == "ok"]
    print(f"{len(ok)} of {len(links)} reports saved, {sum(int(r['pages']) for r in ok)} pages, {sum(int(r['bytes']) for r in ok)/1e9:.2f} GB")
