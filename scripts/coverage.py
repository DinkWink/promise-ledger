"""List, for all 100 companies, how many reports we have and why any are missing. Writes data/coverage.csv.
Usage: python scripts/coverage.py   (uses data/ files, plus the notes on reporting pages in work/links_*.txt when they exist)"""
import collections, csv, glob, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def rows(name): return list(csv.DictReader(open(os.path.join(ROOT, "data", name), encoding="utf-8")))
def slug(n): return re.sub(r"[^a-z0-9]", "", n.lower().split("(")[0].replace("é", "e").replace("è", "e"))[:22]
NOT_ENGLISH = {"Toyo Seikan Group Holdings", "Aeon"}      # the only files we could fetch are in Japanese
def plain(result):
    if "robots" in result: return "the site's rules do not allow software to fetch the file"
    if "404" in result: return "the link leads to a missing page"
    if "403" in result or "refused" in result: return "the site refused our software"
    return result
def page_notes():
    out = {}
    for p in glob.glob(os.path.join(ROOT, "work", "links_*.txt")):
        for m in re.finditer(r"^## (\S+) \| ([^|]+) \|", open(p, encoding="utf-8").read(), re.M): out[m[1]] = m[2].strip()
    return out
def main():
    docs = collections.defaultdict(list); [docs[r["company"]].append(r) for r in rows("documents.csv")]; notes = page_notes(); out = []; gaps = {r["company"]: r for r in rows("known_gaps.csv")}      # reports we know of but have no file for
    for c in rows("company_list.csv"):
        d = docs.get(c["company"], []); ok = [r for r in d if r["result"] == "ok"]; bad = [r for r in d if r["result"] != "ok"]
        why = sorted({plain(r["result"]) for r in bad}); note = notes.get(slug(c["company"]), "")
        if c["company"] in NOT_ENGLISH: why.append("reports found only in Japanese")
        if not d and c["company"] not in NOT_ENGLISH:
            why.append("the reporting page did not load or refused our software" if re.search("status|blocked|Error|Timeout", note) else "no yearly reports chosen yet")
        elif len({r["year_covered"] for r in ok}) < 3 and not bad and c["company"] not in NOT_ENGLISH: why.append("older reports still to be found")
        g = gaps.get(c["company"]); lost = g["years"].split(";") if g else []
        if g: why.append(f"{', '.join(lost)}: {g['reason']}")
        years = sorted({r["year_covered"] for r in ok}); assert not set(lost) & set(years), c["company"]; state = "none" if not ok else "thin" if len(years) < 3 else "partial" if bad or lost else "ready"
        out.append(dict(company=c["company"], sector=c["sector"], rank=c["rank"], state=state, reports=len(ok), years=";".join(years), missing_reports=len(bad) + len(lost), reason="; ".join(why), reports_page_url=c["reports_page_url"]))
    with open(os.path.join(ROOT, "data", "coverage.csv"), "w", newline="", encoding="utf-8") as f: w = csv.DictWriter(f, list(out[0])); w.writeheader(); w.writerows(out)
    print(dict(collections.Counter(r["state"] for r in out))); return out
if __name__ == "__main__":
    for r in main():
        if r["state"] != "ready": print(f"{r['state']:8s}{r['company'][:34]:36s}{r['sector'][:12]:13s}{r['rank']:>3s}  {r['reports']} saved, {r['missing_reports']} missing  {r['reason']}")
