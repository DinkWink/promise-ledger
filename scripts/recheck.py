"""Give chosen pilot entries a fresh blind second pass under the current codebook. Usage: python scripts/recheck.py RUN_NAME ENTRY_ID [ENTRY_ID ...]
Use it after a rule change. Results go to data/rechecks.json. The pilot's own files are not touched."""
import copy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract as X, rules as R
from llm import Runner, make_client, ROOT
def main(run, ids, runner=None):
    pilot = {e["id"]: e for e in json.load(open(os.path.join(ROOT, "work", "runs", "pilot", "entries.json")))}; es = [copy.deepcopy(pilot[i]) for i in ids]
    r = runner or Runner(make_client(), run); docs = {k: d for k, d in X.read_docs({e["company_id"] for e in es}).items() if k in {e["doc_id"] for e in es}}
    for e in es: e["result"] = e["result_model"]
    again = r.stage("recode", X.recode_requests(docs, es)); X.apply_dates(es, again, R.read_periods()); X.compare(es, again); X.confirm_pictures(es, docs, X.read_pictures)
    path = os.path.join(ROOT, "data", "rechecks.json"); have = json.load(open(path)) if os.path.exists(path) else {}
    have.update({e["id"]: dict(run=run, before=pilot[e["id"]]["disagree"], now=e["disagree"], second=e["second"]) for e in es}); json.dump(have, open(path, "w"), indent=1, ensure_ascii=False)
    print(f"{len(es)} rechecked, {sum(not e['disagree'] for e in es)} now agree. Total spent ${r.committed():.2f}")
if __name__ == "__main__": main(sys.argv[1], sys.argv[2:])
