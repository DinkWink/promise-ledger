"""Look for company reports that are newer than the ones in the dataset. A job on GitHub runs this once a week. It can also be run by hand:
    python scripts/check_new_reports.py              all companies
    python scripts/check_new_reports.py nike tesco   only these
It opens each company's report page once, except where the site already refused our software. It follows the site's robots rules, unless the company gave permission ("allowed" in data/watch.json), and records links that look new. A page that answers "refused" (403) is remembered and not asked again. It downloads no reports, uses no AI, changes no promise and costs nothing.
    data/watch.json             the pages to open and the reports we already have, written by scripts/build_site.py
    data/updates.csv            new links, each with the date it was found and whether the website shows it
    data/report_pages_seen.json what each page linked to last time, so the next run can tell what is new
    data/updates_status.json    when this last ran, and which pages it could not read
On the first look at a page there is nothing to compare with, so only links that name a newer year are recorded.
A link is shown on the website only if it names a report year, is on the company's own site, and is one of a few. Everything else waits in the list for a person."""
import collections, concurrent.futures as cf, datetime, json, os, re, sys, time, unicodedata, urllib.parse, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import robots, site_updates as W
from site_updates import key
from find_links import files
REPORT = re.compile(r"sustainab|\besg\b|impact|annual|integrated|responsib|\bcsr\b|csrd|registration|non.?financial|environment|data.?(book|pack|sheet)|progress|purpose|report", re.I)
OTHER = re.compile(r"quarter|\bq[1-4]\b|half.?year|interim|proxy|slavery|remuneration|presentation|transcript|press.?release|agenda|minutes|articles.of|code.of|tax|pay.?gap|dividend|\bpolicy|assurance|verification|\bghg\b|greenhouse|climate.risk|basis.of|\bh1\b|\b10-?q\b|\b8-?k\b", re.I)
def plain(s): return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())
def words(s): return re.sub(r"[_\-+/%.]+", " ", urllib.parse.unquote(s))
def years(s):
    """Report years named in a link. A date folder such as /2026/03/ or /2026-03/ says when a file was uploaded, so it does not count."""
    s = urllib.parse.unquote(s); s = re.sub(r"/20\d\d[/-](0?[1-9]|1[0-2])/", "/", s); out = {int(y) for y in re.findall(r"(?<!\d)(20[1-3]\d)(?!\d)", s)} | {2000 + int(b) for b in re.findall(r"(?<!\d)20[1-3]\d\s?[-/_]\s?([1-3]\d)(?!\d)", s)} | {2000 + int(y) for y in re.findall(r"(?i)(?<![a-z])fy\s?'?([1-3]\d)(?!\d)", s)}
    return {y for y in out if y <= datetime.date.today().year + 1}
def fetch(url, get=requests.get, check=robots.check, pause=time.sleep):
    """Open one page. Every redirect is checked against the robots rules before it is followed. A refusal is final: no second try, no way around it."""
    for _ in range(6):
        ok, wait, why = check(url)
        if not ok: return url, None, f"the site's rules do not allow it ({why})"
        pause(max(4, min(wait, 30))); r = get(url, headers={"User-Agent": robots.UA}, timeout=40, allow_redirects=False)
        if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"): url = urllib.parse.urljoin(url, r.headers["location"]); continue
        return url, (r.text if r.status_code == 200 else None), "ok" if r.status_code == 200 else f"the site answered {r.status_code}"
    return url, None, "too many redirects"
def pick(links, known, before, newest):
    """Links worth a look. before is None on the first look at a page."""
    out = {}
    for u, label in links:
        u = u.rstrip("\\"); k = key(u); text = words(label + " " + urllib.parse.urlsplit(u).path.rsplit("/", 1)[-1]); y = max(years(label + " " + u), default=0)
        if k in known or before is not None and k in before or not REPORT.search(text) or OTHER.search(text): continue
        if y > newest or before is not None and (not y or y == newest): out.setdefault(k, (y, label, u))
    return sorted(out.values(), key=lambda x: (-x[0], x[1]))
def site(host):
    """The part of an address a company owns: reports.example.co.uk gives example.co.uk."""
    x = host.lower().split("."); return ".".join(x[-3:] if len(x) > 2 and len(x[-1]) == 2 and x[-2] in ("co", "com", "org", "net", "gov", "ac") else x[-2:])
def name(label, url):
    """A readable title. A link that only says "Download" is named after its file."""
    clean = lambda t: re.sub(r"\s+", " ", "".join(c for c in t if unicodedata.category(c)[0] != "C" or c == " ")).strip(" =+-@|,.")
    t = clean(re.sub(r"\s+", " ", label))
    if len(t) < 9 or not REPORT.search(t):
        f = re.sub(r"\.pdf.*$", "", urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1], flags=re.I); t = re.sub(r"(?i)( (en|eng|english|final|web|vf|v?\d))+$", "", clean(words(f)))
    return t if len(t) <= 110 else t[:107].rsplit(" ", 1)[0] + "..."
def judge(c, y, label, url):
    """(state, why). Only plain cases are shown without a person looking."""
    u = urllib.parse.urlsplit(url); said = max(years(label + " " + words(u.path.rsplit("/", 1)[-1])), default=0)
    if u.scheme != "https": return "held", "not a secure link"
    if u.netloc.lower() not in c["hosts"] and site(u.netloc) != site(urllib.parse.urlsplit(c["page"]).netloc): return "held", "on a site we have not used for this company"
    if not said: return "held", "no report year in its name"
    if said < c["newest"]: return "held", "covers a year we already have"
    return "shown", ""
MANY = 5      # more new links than this at one company usually means its page was rebuilt
def main(only=(), get=requests.get, check=robots.check, pause=time.sleep):
    watch = W.load("watch.json", None); cos = [c for c in watch["companies"] if not only or any(plain(o) in plain(c["name"]) for o in only)]
    if not cos: sys.exit("No company matches " + ", ".join(only))
    seen, old = W.load("report_pages_seen.json", {}), W.load("updates.csv", []); hosts = collections.defaultdict(list); [hosts[urllib.parse.urlsplit(c["page"]).netloc].append(c) for c in cos]
    def host(cs):
        out = []
        for c in cs:
            if c["refused"] or "refused" in seen.get(c["name"], {}): out.append((c, [], "refused before, so not asked again")); continue
            own = site(urllib.parse.urlsplit(c["page"]).netloc); may = (lambda u, own=own: (True, 0, "the company gave permission") if site(urllib.parse.urlsplit(u).netloc) == own else check(u)) if c.get("allowed") else check
            try: url, text, why = fetch(c["page"], get, may, pause)
            except requests.RequestException as e: url, text, why = c["page"], None, "could not be reached (" + type(e).__name__ + ")"
            out.append((c, files(url, text)[0] if text else [], why))
        return out
    today, new, closed = datetime.date.today().isoformat(), [], []; print(f"Opening {len(cos)} report pages, slowly. This takes a few minutes.")
    with cf.ThreadPoolExecutor(6) as ex: done = sorted((x for part in ex.map(host, hosts.values()) for x in part), key=lambda x: x[0]["name"].lower())
    before = [c for c, _, _ in done if seen.get(c["name"], {}).get("links") and "refused" not in seen[c["name"]] and not c["refused"]]; now = {c["id"] for c, links, _ in done if links}
    if before and sum(c["id"] in now for c in before) < len(before) / 2: sys.exit(f"Only {sum(c['id'] in now for c in before)} of the {len(before)} pages that opened before opened now. Nothing was saved.")
    listed = {key(r["link"]) for r in old}
    for c, links, why in done:
        n = c["name"]; mine = []
        if why == "the site answered 403": seen[n] = {**seen.get(n, {}), "refused": today}
        if not links: closed.append(c["id"]); print(f"  could not read {n}: {why if why != 'ok' else 'the page shows our software no report links'}"); continue
        for y, label, u in pick(links, set(c["known"]), set(seen[n]["links"]) if "links" in seen.get(n, {}) else None, c["newest"]):
            if key(u) not in listed: listed.add(key(u)); state, why = judge(c, y, label, u); mine.append(dict(zip(W.HEAD, (today, c["id"], n, max(years(label + " " + words(urllib.parse.urlsplit(u).path.rsplit("/", 1)[-1])), default="not given"), name(label, u), u, c["page"], state, why))))
        if sum(r["state"] == "shown" for r in mine) > MANY: [r.update(state="held", why="many new links at once") for r in mine]
        new += mine; seen[n] = {**seen.get(n, {}), "checked": today, "links": sorted({key(u) for u, _ in links} | set(seen.get(n, {}).get("links", [])))}
    W.save("updates.csv", old + new); W.save("report_pages_seen.json", seen)
    if not only: W.save("updates_status.json", dict(checked=today, closed=sorted(closed)))
    for st in ("shown", "held"):
        print(f"\n{sum(r['state'] == st for r in new)} new links {st}:"); [print(f"  {r['company']}: {r['title']}{' (' + r['why'] + ')' if r['why'] else ''}\n      {r['link']}") for r in new if r["state"] == st]
if __name__ == "__main__": main(sys.argv[1:])
