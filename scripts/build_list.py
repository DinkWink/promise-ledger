"""Rank candidates, freeze the 100-company list and draw the pilot. Rules: docs/company_selection.md.
Usage: build_list.py --check | --freeze YYYY-MM-DD | --draw
Reads work/frame/<sector>.csv (research) and data/list_rulings.csv (logged judgment calls)."""
import csv, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECTORS, SEED = ["food", "household", "retail", "clothing", "packaging"], 20261223
FINAL = os.path.join(ROOT, "data", "company_list.csv")
def load(path): return list(csv.DictReader(open(path, encoding="utf-8"))) if os.path.exists(path) else []
def years(r): return sorted({y for y in r["english_report_years"].replace(",", ";").split(";") if y.strip().isdigit() and 2015 <= int(y) <= 2025})
def rank(sector):
    rulings = [x for x in load(os.path.join(ROOT, "data", "list_rulings.csv")) if x["sector"] == sector]; used = set(); out = []
    for r in load(os.path.join(ROOT, "work", "frame", sector + ".csv")):
        r["in_sector"] = r["in_sector"].strip().lower(); r["ruling"] = r["provisional"] = ""
        for i, x in enumerate(rulings):
            if x["company"] != r["company"]: continue
            used.add(i); r[x["field"]] = x["value"]
            if x["field"] == "in_sector": r["ruling"] = x["reason"]
            if x["field"] == "revenue_millions": r["revenue_url"], r["revenue_quote"], r["revenue_page"], r["source_type"] = x["source"], "", "", x["reason"]
        try: rev = float(r["revenue_millions"])
        except ValueError: rev = None
        if rev is None: r.update(usd=None, why="revenue " + (r["revenue_millions"] or "not found"))
        elif not r["fy_end"].strip(): r.update(usd=None, why=r["ruling"] or "no fiscal year stated for the revenue figure")
        elif r["fy_end"] > "2026-06-30": r.update(usd=None, why="fiscal year ends after 30 June 2026")
        else:
            rate, n, start = fx.average(r["currency"], r["fy_end"]); r.update(usd=rev * rate, fx_rate=f"{rate:.6g}", fx_from=start, why="")
        if not r["why"] and r["in_sector"] != "yes": r["why"] = "sector: " + (r["ruling"] or r["sector_reason"] or r["in_sector"])
        if not r["why"] and len(years(r)) < 5: r["why"] = f"only {len(years(r))} years of English reports found"
        out.append(r)
    assert len(used) == len(rulings), [x['company'] for i, x in enumerate(rulings) if i not in used]
    return sorted(out, key=lambda r: -(r["usd"] or 0))
if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "--draw":
        rows = load(FINAL); rng = random.Random(SEED); out = []
        for s in SECTORS:                                   # one draw per sector, in this fixed order
            pick = rng.randint(2, 20); out += [(s, 1, "largest"), (s, pick, "random")]
        for s, n, how in out:
            r = next(x for x in rows if x["sector"] == s and x["rank"] == str(n)); print(f"{s:10s} rank {n:2d} {how:8s} {r['company']}")
        sys.exit()
    final, skipped = [], []
    for s in SECTORS:
        n = 0; print(f"\n## {s}")
        for r in rank(s):
            usd = f"{r['usd']/1000:8.1f}" if r["usd"] else "       ?"
            if r["why"]: skipped.append(r); print(f"   -- {usd}  {r['company'][:34]:34s} SKIP {r['why'][:110]}"); continue
            n += 1; r["rank"] = n
            if n <= 25: print(f"   {n:2d} {usd}  {r['company'][:34]:34s} FY to {r['fy_end']}  years {len(years(r))}  {'PROVISIONAL' if r['provisional'] else ''}")
            if n <= 20: final.append(r)
            else: r["why"] = "below rank 20"; skipped.append(r)
    if mode == "--freeze":
        assert not os.path.exists(FINAL), "List is already frozen. Changes need a logged correction."
        cols = "sector rank company parent country usd_millions revenue_millions currency fx_rate fx_from fy_label fy_end revenue_quote revenue_url revenue_page source_type largest_segment english_report_years reports_page_url corporate_changes ruling provisional notes frozen_on".split()
        for r in final: r.update(usd_millions=f"{r['usd']:.0f}", frozen_on=sys.argv[2])
        for path, rows, cs in ((FINAL, final, cols), (os.path.join(ROOT, "data", "company_list_skipped.csv"), skipped, ["sector", "company", "usd_millions", "why", "revenue_url", "sector_reason", "english_report_years", "reports_page_url", "notes"])):
            for r in rows: r.setdefault("usd_millions", f"{r['usd']:.0f}" if r["usd"] else "not found")
            w = csv.DictWriter(open(path, "w", newline="", encoding="utf-8"), cs, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
        print("\nfrozen:", len(final), "companies;", len(skipped), "skipped")
