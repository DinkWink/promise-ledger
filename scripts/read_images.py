"""Some PDFs store letters under the wrong codes, so their text comes out scrambled. This finds such pages and reads them from the page picture.
Usage: python scripts/read_images.py            (lists every report with scrambled pages)
       python scripts/read_images.py DOC_ID ... (also reads pages with no text at all, such as full-page graphics; replaces the text of those pages; pages are listed in data/image_read_pages.csv)"""
import csv, glob, json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pypdfium2
from llm import ROOT
from textmatch import PDF_LOCK
WORDS = {w.strip().lower() for w in open("/usr/share/dict/words")}
def known(text):
    """Share of longer words that are in the dictionary, or None when the page has too few words to judge."""
    w = [v.lower() for v in re.findall(r"[^\W\d_]{4,}", text)]
    return sum(v in WORDS or v.rstrip("s") in WORDS or v[:-2] in WORDS for v in w) / len(w) if len(w) >= 25 else None
ODD = re.compile(r"[\u0180-\u024f\ufffd\x01-\x08\x0e-\x1f]|[\u0100-\u017f]{2,}")      # letters that real English pages almost never hold
def odd(text): w = text.split(); o = sum(bool(ODD.search(v)) for v in w); return o >= 5 and o > .01 * len(w)
def scrambled(pages): return [n for n, t in enumerate(pages, 1) if (known(t) if known(t) is not None else 1) < .45 or odd(t)]
def rejoin(text):
    """Words split by a hyphen at the end of a line are joined again when the joined word is in the dictionary."""
    ok = lambda w: w.lower() in WORDS or w.lower().rstrip("s") in WORDS or re.sub(r"(ing|ed|es|ly)$", "", w.lower()) in WORDS
    return re.sub(r"([^\W\d_]+)-\n([^\W\d_]+)", lambda m: m[1] + m[2] if ok(m[1] + m[2]) else m[0], text)
def read(k, pages):
    """The Mac's reading of these pages of one report, from their pictures: {page: text}."""
    if not pages: return {}
    tool = os.path.join(ROOT, "work", "ocr"); path = next(r["file"] for r in csv.DictReader(open(os.path.join(ROOT, "data", "documents.csv"), encoding="utf-8")) if r["doc_id"] == k)
    if not os.path.exists(tool): subprocess.run(["swiftc", "-O", os.path.join(ROOT, "scripts", "ocr.swift"), "-o", tool], check=True)
    with tempfile.TemporaryDirectory() as tmp:
        names = {os.path.join(tmp, f"{n}.png"): n for n in pages}
        with PDF_LOCK:
            pdf = pypdfium2.PdfDocument(os.path.join(ROOT, path))
            for f, n in names.items(): pdf[n-1].render(scale=2.5).to_pil().save(f)
            pdf.close()
        def run(i):
            part = list(names)[i::4]; out = os.path.join(tmp, f"{i}.json")
            if not part: return {}
            subprocess.run([tool, out, *part], check=True); return json.load(open(out))
        with ThreadPoolExecutor(4) as ex: return {names[p]: t for d in ex.map(run, range(4)) for p, t in d.items()}
def main(ids):
    if not ids:
        for p in sorted(glob.glob(os.path.join(ROOT, "work", "text", "*.json"))):
            t = json.load(open(p)); b = scrambled(t)
            if b: print(os.path.basename(p)[:-5], len(b), "of", len(t), "pages look scrambled", b[:12])
        return
    log = os.path.join(ROOT, "data", "image_read_pages.csv"); rows = [r for r in csv.DictReader(open(log))] if os.path.exists(log) else []
    for k in ids:
        cache = os.path.join(ROOT, "work", "text", k + ".json"); text = json.load(open(cache)); todo = scrambled(text); blank = [n for n, t in enumerate(text, 1) if len(t.strip()) < 40]
        # In a badly scrambled report even the readable-looking pages mix good and bad lines, so read all of it from pictures.
        if len(todo) > .3 * len(text): todo = list(range(1, len(text) + 1))
        got = read(k, sorted(set(todo) | set(blank))); got = {n: t for n, t in got.items() if n in todo or len(t.strip()) >= 40}      # photo pages stay blank
        for n, t in got.items(): text[n-1] = rejoin(t)
        json.dump(text, open(cache, "w")); done = {int(r["page"]) for r in rows if r["doc_id"] == k} | set(got)      # keep pages listed by an earlier run
        rows = [r for r in rows if r["doc_id"] != k] + [dict(doc_id=k, page=n) for n in sorted(done)]
        print(k, "read", len(got), "pages from pictures; still scrambled:", scrambled(text))
    w = csv.DictWriter(open(log, "w", newline=""), ["doc_id", "page"]); w.writeheader(); w.writerows(rows)
if __name__ == "__main__": main(sys.argv[1:])
