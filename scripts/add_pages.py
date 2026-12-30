"""Read chosen pages again under the current codebook, with the same quote check and blind second pass as a full run.
Usage: python scripts/add_pages.py RUN_NAME WORD DOC_ID:PAGE [DOC_ID:PAGE ...] [--plan]
--plan reads with Claude plan usage, as scripts/plan.py does: run the same command again after each step's readers finish. WORD can be . to keep everything.
Keeps only entries that mention WORD and are not already recorded, and writes them to data/additions.json.
They stay out of the pilot's own files: the pilot's numbering, and the accuracy samples drawn from it, must not move."""
import collections, glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract as X, rules as R
from textmatch import norm
from llm import Runner, make_client, ROOT
def main(run, word, wanted, runner=None):
    flags = collections.defaultdict(list)
    for w in wanted: k, n = w.rsplit(":", 1); flags[k].append(int(n))
    r = runner or Runner(make_client(), run); docs = {k: d for k, d in X.read_docs({k.split("_")[0] for k in flags}).items() if k in flags}
    entries, bad, notes = X.check(docs, r.stage("extract", X.extract_requests(docs, flags)), flags); print(f"{len(entries)} found, {len(bad)} failed the quote check")
    path = os.path.join(ROOT, "data", "additions.json"); have = json.load(open(path)) if os.path.exists(path) else []
    full = [f for f in glob.glob(os.path.join(ROOT, "work", "runs", "*", "entries.json")) if re.fullmatch(r"pilot|(scale|plan)\d+", os.path.basename(os.path.dirname(f)))]
    old = [e for f in full for e in json.load(open(f))] + [e for e in have if e["added_by"] != run]
    def tracing(e): return bool(re.search(r"trac(e|ing)|origin|known", e["subject"] + " " + e["target"], re.I))  # one table row can hold a tracing target and a sourcing target
    def known(e): return any(x["doc_id"] == e["doc_id"] and x["page"] == e["page"] and tracing(x) == tracing(e) and (norm(x["quote"]) in norm(e["quote"]) or norm(e["quote"]) in norm(x["quote"])) for x in old)
    entries = [e for e in entries if re.search(word, " ".join((e["quote"], e["subject"], e["scope"])), re.I) and not known(e)]
    for n, e in enumerate(entries, 1): e["id"] = f"{e['doc_id']}-{run}{n:02d}"
    again = r.stage("recode", X.recode_requests(docs, entries)); X.apply_dates(entries, again, R.read_periods()); X.compare(entries, again); X.confirm_pictures(entries, docs, X.read_pictures)
    json.dump([e for e in have if e["added_by"] != run] + [dict(e, added_by=run) for e in entries], open(path, "w"), indent=1, ensure_ascii=False); print(f"{len(entries)} added. Total spent ${r.committed():.2f}")
if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--plan"]
    if "--plan" not in sys.argv: main(a[0], a[1], a[2:]); sys.exit()
    import plan
    try: main(a[0], a[1], a[2:], runner=plan.PlanRunner(a[0]))
    except plan.Waiting as w: print(w); print("model:", w.model); print("rules:", w.rules); [print("job:", j) for j in w.jobs]
