"""Download one public file if the site's robots.txt allows it.
Usage: python polite_get.py URL OUTFILE
Prints a one-line JSON record (link, date, size, page count, SHA-256 hash)."""
import sys, os, json, hashlib, datetime, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import robots
from textmatch import pdf_length
UA = robots.UA

def get(url, out, timeout=60):
    rec = {"url": url, "file": out, "retrieved": datetime.date.today().isoformat()}
    try:
        ok, wait, why = robots.check(url)
        rec["robots"] = why
        if not ok:
            rec["result"] = "blocked: " + why; return rec
        r = requests.get(url, headers={"User-Agent": UA}, timeout=timeout)
        rec["status"] = r.status_code
        if r.url != url:
            rec["final_url"] = r.url
            ok, _, why = robots.check(r.url)
            if not ok:
                rec["result"] = "blocked after redirect: " + why; return rec
        if r.ok and r.content[:1024].lstrip()[:5] == b"%PDF-":
            os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
            open(out, "wb").write(r.content)
            rec.update(bytes=len(r.content), sha256=hashlib.sha256(r.content).hexdigest(),
                       pages=pdf_length(out), result="ok")
        else:
            rec["result"] = f"not a PDF or refused ({r.status_code}): " + r.headers.get("content-type", "")
    except Exception as e:
        rec["result"] = "error: " + type(e).__name__
    return rec

if __name__ == "__main__":
    print(json.dumps(get(sys.argv[1], sys.argv[2])))
