"""Prepare the full check behind "no longer mentioned" (codebook section 6). Usage: python scripts/last_seen.py
Reads data/last_seen_goals.csv and writes one reading pack per company to work/last_seen/. Uses no AI and costs nothing.
A pack holds the goals, then the later reports. Where `pages` is a pattern, only pages that match it are included, because every page was already read in the main run."""
import csv, gzip, json, os, re, textwrap
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, "work", "last_seen"); LIMIT = 330000      # characters in one pack
def rows(name):
    with open(os.path.join(ROOT, "data", name), newline="", encoding="utf-8") as f: return list(csv.DictReader(f))
def one(s): return " ".join(str(s).split())
def load(name):
    with gzip.open(os.path.join(ROOT, "data", "dataset", name + ".json.gz")) as f: return json.load(f)
def main():
    os.makedirs(OUT, exist_ok=True); E = {e["id"]: e for e in load("entries")}; G = {g["id"]: g for g in load("groups")}; docs = [d for d in rows("documents.csv") if d["result"] == "ok"]; by = {}
    for r in rows("last_seen_goals.csv"): by.setdefault(r["pack"], []).append(r)
    for pack, rs in by.items():
        lines, later = ["GOALS"], {}
        for r in rs:
            es = sorted((E[i] for i in r["entries"].split()), key=lambda e: (e["year_covered"], e["doc_id"], e["page"])); last = es[-1]
            lines.append(f"\n{r['goal_id']}: {r['goal']}"); lines += [f"  {e['doc_id']} p{e['page']}: \"{one(e['quote'])}\" (target: {one(e['target'])}; deadline: {one(e['deadline'])}; reported: {one(e['result_figure'])})" for e in es[-6:]]
            for d in docs:
                if d["company_id"] == last["company_id"] and (d["year_covered"], d["doc_id"]) > (last["year_covered"], last["doc_id"]): later[d["doc_id"]] = d
        parts, size, blank = [[]], 0, []
        for k in sorted(later):
            text = json.load(open(os.path.join(ROOT, "work", "text", k + ".json"), encoding="utf-8")); n = 0
            for i, t in enumerate(text, 1):
                if len(one(t)) < 40: blank.append(f"{k} p{i}")
                if rs[0]["pages"] != "all" and not re.search(rs[0]["pages"], t, re.I): continue
                block = f"\n=== {k} page {i} ===\n" + "\n".join(textwrap.wrap(one(t), 1000)); n += 1
                if size + len(block) > LIMIT: parts.append([]); size = 0
                parts[-1].append(block); size += len(block)
            print(f"  {pack}: {k} {n} of {len(text)} pages")
        for i, p in enumerate(parts, 1): open(os.path.join(OUT, f"{pack}-{i}.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n\nLATER REPORTS\n" + "".join(p) + "\n")
        print(f"{pack}: {len(parts)} pack(s), {sum(len(x) for p in parts for x in p) // 4000}k tokens; pages with almost no text: {len(blank)} {blank[:12]}")
if __name__ == "__main__": main()
