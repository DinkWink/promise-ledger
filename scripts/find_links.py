"""List PDF links on company reporting pages, following robots rules. Usage: find_links.py NAME=URL ...
Output is a worksheet for choosing reports by hand (work/links/<name>.tsv); nothing is downloaded."""
import html, os, re, sys, time, urllib.parse, concurrent.futures as cf, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import robots
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "work", "links")
def files(url, text):
    """The report-like files a page links to, as (address, link text), and how many links it has in all."""
    text = html.unescape(text).replace("\\/", "/").replace("\\u002F", "/"); found = {}
    for m in re.finditer(r'<a\b[^>]*?href="([^"]+)"[^>]*>(.*?)</a>', text, re.S | re.I):
        label = re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", m[2])).strip(); found.setdefault(urllib.parse.urljoin(url, m[1].strip()), label)
    for m in re.finditer(r'["\'(]((?:https?:)?/[^"\'()<>\s]+?\.pdf[^"\'()<>\s]*)', text, re.I): found.setdefault(urllib.parse.urljoin(url, m[1]), "")
    return [(u, l) for u, l in found.items() if re.search(r"\.pdf|/download|/file/", u, re.I)], len(found)
def page(name, url):
    try:
        ok, wait, why = robots.check(url)
        if not ok: return name, url, f"blocked: {why}", []
        r = requests.get(url, headers={"User-Agent": robots.UA}, timeout=40); time.sleep(max(4, min(wait, 30)))
    except Exception as e: return name, url, type(e).__name__, []
    if r.status_code != 200: return name, url, f"status {r.status_code}", []
    pdfs, n = files(url, r.text)
    return name, url, f"ok, {len(pdfs)} files of {n} links", pdfs
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); by = {}
    for a in sys.argv[1:]: n, u = a.split("=", 1); by.setdefault(urllib.parse.urlsplit(u).netloc, []).append((n, u))
    with cf.ThreadPoolExecutor(8) as ex:
        for rows in ex.map(lambda jobs: [page(*j) for j in jobs], by.values()):
            for name, url, status, pdfs in rows:
                print(f"\n## {name} | {status} | {url}")
                with open(os.path.join(OUT, name + ".tsv"), "a", encoding="utf-8") as f:
                    for u, l in pdfs: f.write(f"{l}\t{u}\t{url}\n"); print("  ", (l or "-")[:70], "|", u[:190])
