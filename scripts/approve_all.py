"""Record the project lead's group approval of 27 December 2026 (decision 117). Usage: python scripts/approve_all.py
Writes data/review/missed_answers.json: a yes to every item on the three review lists, except the ones in data/approval_exceptions.csv, which stay on the list.
A yes covers only statements where both readings gave the same result. It never lifts a hold, and an answer the project lead already gave one by one is kept."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import combine as C
DAY = "2026-12-27T00:00:00"; NOTE = "Approved as part of the whole list. The project lead did not check this case on its own."
def answers(E, groups, kept):
    """{key: answer}. kept: {goal_id: reason} for the items that stay on the list."""
    out = {}
    def add(key, goal, label, entries):
        assert key not in out, key
        out[key] = dict(answer="unsure" if goal in kept else "right", note=kept.get(goal, NOTE), label=label, entries=entries, saved=DAY, group=True)
    for g in C.missed(E, groups):
        ids = [i for i in g["entries"].split() if E[i]["status"] == "review"]
        if ids: add(ids[0], g["goal_id"], "missed", ids)
    for g in C.compared(E, groups): add(g["entries"].split()[0], g["goal_id"], g["label"], g["entries"].split())
    for x in C.last_seen():
        if C.asks(x) or C.looks_met(x): add(x["key"], x["goal_id"], x["label"], x["entries"])
    return out
if __name__ == "__main__":
    E, _, groups, _ = C.build(); kept = {r["goal_id"]: r["reason"] for r in C.rows("approval_exceptions.csv")}; new = answers(E, groups, kept)
    missing = set(kept) - {next((g["id"] for g in groups if set(g["ids"]) & set(a["entries"])), "") for a in new.values()}; assert not missing, missing
    a = {**new, **{k: v for k, v in C.answers().items() if not v.get("group")}}
    with open(os.path.join(C.ROOT, "data", "review", "missed_answers.json"), "w", encoding="utf-8") as f: f.write(json.dumps(a, indent=1, ensure_ascii=False))
    print(len(a), "answers:", sum(v["answer"] == "right" for v in a.values()), "yes,", sum(v["answer"] != "right" for v in a.values()), "kept on the list")
