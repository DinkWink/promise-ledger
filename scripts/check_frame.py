"""Open each company's revenue source and check that the figure and quote are really there.
Usage: check_frame.py SECTOR [SECTOR ...]    Writes work/frame/<sector>.checked.json
Results: ok = figure and quote found; figure only = number found, quote wording differs;
NOT FOUND = page opened but the number is not on it; closed = we may not or could not open it."""
import csv, json, os, re, sys, html, hashlib, time, collections, urllib.parse, concurrent.futures as cf, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import robots; from textmatch import norm, pdf_pages
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); CACHE = os.path.join(ROOT, "raw", "frame", "checks"); os.makedirs(CACHE, exist_ok=True)
def forms(v):
    """Ways a report may print the same number: 87,032 / 87 032 / 87.0 / 87.03 / 0.087 trillion."""
    v = float(v); out = set()
    for scale in (1, 1000, 1/1000, 1/100, 1/1_000_000):
        x = v * (1000 if scale == 1000 else scale)
        for d in (0, 1, 2, 3):
            s = f"{x:,.{d}f}"
            if len(re.sub(r"\D", "", s).strip("0")) >= 3: out |= {s, s.replace(",", " "), s.replace(",", "."), s.replace(",", ""), s.replace(",", "'")}
    return out
def text_of(url, page):
    key = os.path.join(CACHE, hashlib.sha1(url.encode()).hexdigest()[:16])
    if "sec.gov" in url: return None, "closed: SEC asks scripts for contact details"
    if not os.path.exists(key):
        ok, wait, why = robots.check(url)
        if not ok: return None, "closed: " + why
        r = requests.get(url, headers={"User-Agent": robots.UA}, timeout=45)
        if not r.ok: return None, f"closed: site answered {r.status_code}"
        open(key, "wb").write(r.content); time.sleep(3)
    b = open(key, "rb").read()
    if b[:1024].lstrip()[:5] == b"%PDF-":
        d = pdf_pages(key)
        if str(page).strip().isdigit() and 1 <= int(page) <= len(d): return d[int(page) - 1], "pdf page"
        return "\n".join(d[:40]), "pdf, page not given"
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", b.decode("utf-8", "replace")); return html.unescape(re.sub(r"<[^>]+>", " ", t)), "web page"
def check(r):
    if not re.fullmatch(r"\d+(\.\d+)?", r["revenue_millions"].strip()): return "no figure recorded"
    if not r["revenue_url"].startswith("http"): return "no source link"
    try: t, how = text_of(r["revenue_url"], r["revenue_page"])
    except Exception as e: return "closed: " + type(e).__name__
    if t is None: return how
    n = norm(t); num = any(re.search(r"(?<![\d.,])" + re.escape(norm(f)) + r"(?![\d])", n) for f in forms(r["revenue_millions"])); q = norm(r["revenue_quote"]).strip('"') in n if r["revenue_quote"].strip() else False
    return f"{'ok' if num and q else 'figure only' if num else 'NOT FOUND'} ({how})"
if __name__ == "__main__":
    for s in sys.argv[1:]:
        rows = list(csv.DictReader(open(os.path.join(ROOT, "work", "frame", s + ".csv"), encoding="utf-8"))); by = collections.defaultdict(list)
        for i, r in enumerate(rows): by[urllib.parse.urlsplit(r["revenue_url"]).netloc].append(i)
        res = {}
        with cf.ThreadPoolExecutor(8) as ex:
            for part in ex.map(lambda ix: [(i, check(rows[i])) for i in ix], by.values()): res.update(part)
        json.dump({rows[i]["company"]: v for i, v in res.items()}, open(os.path.join(ROOT, "work", "frame", s + ".checked.json"), "w"), indent=1)
        print(f"## {s}: ", dict(collections.Counter(v.split(" (")[0].split(":")[0] for v in res.values())))
        for i in sorted(res): print(f"  {rows[i]['company'][:28]:28s} {rows[i]['in_sector']:8s} {rows[i]['revenue_millions']:>10s} {rows[i]['currency']:4s} {res[i]:44s} {rows[i]['revenue_url'][:95]}")
