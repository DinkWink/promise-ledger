"""Show newly found reports on the website. Used by scripts/build_site.py here, and by the weekly job on GitHub (.github/workflows/update.yml).
It only fills the marked places in pages that already exist: the Updates page, the home page and the company pages. It never touches a promise, a label or a count.
    python scripts/site_updates.py                 fill the pages in docs/ (this is what GitHub runs)
    python scripts/site_updates.py --take FOLDER   bring what the weekly job found, in a downloaded copy of the GitHub project, into this folder
    data/watch.json            the pages to open and the reports we already have, written by scripts/build_site.py
    data/updates.csv           every new link that was found, and whether it is shown
    data/updates_status.json   when the last check ran and which pages it could open"""
import csv, datetime, html, json, os, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import text_edits as T
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); DATA = os.path.join(ROOT, "data")
HEAD = "found_on company_id company year title link report_page state why".split()
h = lambda s: html.escape(str(s), quote=True)
def load(name, empty, data=None):
    p = os.path.join(data or DATA, name)
    if not os.path.exists(p): return empty
    with open(p, newline="", encoding="utf-8") as f: return list(csv.DictReader(f)) if name.endswith(".csv") else json.load(f)
def save(name, x, data=None):
    p = os.path.join(data or DATA, name)
    with open(p + ".new", "w", newline="", encoding="utf-8") as f:
        if name.endswith(".csv"): w = csv.DictWriter(f, HEAD, lineterminator="\n"); w.writeheader(); w.writerows(x)
        else: json.dump(x, f, indent=0, ensure_ascii=False, sort_keys=True); f.write("\n")
    os.replace(p + ".new", p)
def day(s): d = datetime.date.fromisoformat(s); return f"{d:%B} {d.day}, {d.year}"
def key(u):
    p = urllib.parse.urlsplit(u); return p.netloc.lower().removeprefix("www.") + urllib.parse.unquote(p.path).rstrip("/\\").lower()
def fill(text, name, new):
    """Put new between <!--name--> and <!--/name-->. Anything else in the page stays as it is."""
    a, b = f"<!--{name}-->", f"<!--/{name}-->"
    if text.count(a) != 1 or text.count(b) != 1: raise SystemExit(f"the place for {name} was not found")
    return text[:text.index(a) + len(a)] + new + text[text.index(b):]
def shown(ups): return sorted((u for u in ups if u["state"] == "shown"), key=lambda u: (u["found_on"], u["company"]), reverse=True)
def short(u):
    """The title without the company's name in front, which stands next to it anyway."""
    t, c = u["title"], u["company"] + " "; return t[len(c):] if t.lower().startswith(c.lower()) and len(t) > len(c) + 8 else t
def render(docs, watch, ups, status, edits=None, used=None):
    edits = T.load() if edits is None else edits
    cos = {c["id"]: c for c in watch["companies"]}; new = shown(ups)
    done = {c["id"]: set(c["read"]) for c in cos.values()}; isread = lambda u: key(u["link"]) in done.get(u["company_id"], ())
    link = lambda u: f'<a class="src" href="{h(u["link"])}" rel="noopener">{h(short(u))}</a>'
    row = lambda u: f'<li><time datetime="{u["found_on"]}">{day(u["found_on"])}</time><div><h3><a href="company/{u["company_id"]}.html">{h(u["company"])}</a></h3><p>{link(u)}</p><p class="st">{"Read. Its promises are in the dataset." if isread(u) else "Not read yet. Nothing from it is in the dataset."}</p></div></li>'
    when = f'<time id="ran" datetime="{status["checked"]}">{day(status["checked"])}</time>'
    def put(path, *pairs):
        p = os.path.join(docs, path); t = old = open(p, encoding="utf-8").read()
        for a, b in pairs: t = fill(t, a, T.apply(b, edits, "../" * path.count("/"), used))
        if t != old: open(p, "w", encoding="utf-8").write(t)
    put("updates.html", ("ran", f'<p class="fine">Last checked {when}.<span id="late" hidden> The weekly check seems to have stopped, so newer reports may be missing here.</span></p>'),
        ("new", f'<ol class="news">{"".join(map(row, new))}</ol>' if new else "<p>No new reports since we read the last ones.</p>"))
    top = "".join(f'<li><a href="company/{u["company_id"]}.html">{h(u["company"])}</a> <span class="names">{h(short(u))}</span></li>' for u in list({u["company_id"]: u for u in reversed(new)}.values())[::-1][:3])      # one per company
    put("index.html", ("news", f'<div><h2 class="plainh">New reports</h2><p>Last checked {when.replace(chr(32) + "id=" + chr(34) + "ran" + chr(34), "")}</p></div>{f"<ul>{top}</ul>" if top else "<p>None since we read the last ones.</p>"}<a class="go" href="updates.html">See what’s new</a>'))
    for c in cos.values():
        mine = [u for u in new if u["company_id"] == c["id"] and not isread(u)]
        put(f'company/{c["id"]}.html', ("newrep", "".join(f'<p class="newrep"><strong>New report found {day(u["found_on"])}:</strong> {link(u)}. We have not read it yet, so nothing from it is on this page.</p>' for u in mine)))
def take(folder):
    """Join what the weekly job found with what is here. Nothing already here is lost."""
    there = os.path.join(folder, "data"); ups = load("updates.csv", []); have = {key(u["link"]) for u in ups}
    more = [u for u in load("updates.csv", [], there) if key(u["link"]) not in have]; save("updates.csv", sorted(ups + more, key=lambda u: (u["found_on"], u["company"])))
    a, b = load("report_pages_seen.json", {}), load("report_pages_seen.json", {}, there)
    for c, x in b.items():
        y = a.setdefault(c, {})
        if "links" in x: y["links"] = sorted(set(x["links"]) | set(y.get("links", []))); y["checked"] = max(x["checked"], y.get("checked", ""))
        if "refused" in x: y.setdefault("refused", x["refused"])
    save("report_pages_seen.json", a); s, t = load("updates_status.json", {}), load("updates_status.json", {}, there)
    if t and t["checked"] > s.get("checked", ""): save("updates_status.json", t)
    print(len(more), "new links taken from the weekly job")
if __name__ == "__main__":
    if sys.argv[1:2] == ["--take"]: take(sys.argv[2])
    else: render(os.path.join(ROOT, "docs"), load("watch.json", None), load("updates.csv", []), load("updates_status.json", None)); print("pages filled")
