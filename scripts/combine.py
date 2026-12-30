"""Join every finished run into one dataset, apply the hand-made fixes, and list the missed goals a person must review.
Usage: python scripts/combine.py    Writes data/dataset/*.json.gz and data/review/missed.csv. Uses no AI and costs nothing.
Nothing here is published. A "missed" label stays in review until it is approved in data/review/missed_answers.json. The project lead approved the lists as a group (decision 117)."""
import collections, csv, gzip, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPLACED_RUNS = {"plan36", "plan60"}      # plan48 and plan61 took their place
PERSON = ("result 'met' always needs a person", "result 'missed' always needs a person", "result 'partly met' always needs a person")
RESULTS = ("met", "missed", "partly met")
def load(path):
    with gzip.open(os.path.join(ROOT, path)) as f: return json.load(f)
def rows(name):
    with open(os.path.join(ROOT, "data", name), newline="", encoding="utf-8") as f: return list(csv.DictReader(f))
def readings(e): return {e["result"], (e.get("second") or {}).get("result")}
def status(e, holds):
    """(status, reason). released: both codings agree, or differ only on topic or only on measure (decision 59).
    review: the codings agree, but the result came from comparing figures, so a person decides. held: not for publication yet."""
    if e["id"] in holds: return "held", "held by hand: " + holds[e["id"]]
    sorting = [d for d in e["disagree"] if d in ("topic", "measure")]; rest = [d for d in e["disagree"] if d not in ("topic", "measure") + PERSON]
    if rest or len(sorting) > 1: return "held", "; ".join(e["disagree"])
    if "missed" in readings(e): return "review", "every missed label needs approval"
    if any(d in PERSON for d in e["disagree"]): return "review", "the result comes from comparing figures"
    return "released", f"decision 59: {sorting[0]}" if sorting else ""
def fix_links(steps, repl, fixes):
    """Turn both kinds of change into one list and apply data/link_fixes.csv to it. Returns (links, fixes that matched nothing)."""
    links = [dict(from_id=s["from_id"], to_id=s["to_id"], labels=sorted(s["labels"]), before=s["before"], after=s["after"], changed=s["changed"], direction=s["direction"], explanation_id=s["explanation_id"], fix="") for s in steps]
    links += [dict(from_id=r["old_id"], to_id=r["new_id"], labels=[r["kind"]], before="", after="", changed=[], direction=[], explanation_id=r["explanation_id"], fix="") for r in repl]
    by = {(l["from_id"], l["to_id"]): l for l in links}; unused = []
    for f in fixes:
        k = f["from_id"], f["to_id"]; now = sorted(f["label_now"].split("; "))
        if k not in by and f["labels_before"] == "not linked": by[k] = dict(from_id=k[0], to_id=k[1], labels=[], before="", after="", changed=[], direction=[], explanation_id="not found", fix=""); links.append(by[k])
        if k not in by:
            if now != ["held"]: unused.append(k)      # a hold on a change that a later comparison no longer makes has nothing left to do
            continue
        by[k]["fix"] = f["reason"]; by[k]["held_by_hand"] = now == ["held"]
        if now != ["held"]: by[k]["labels"] = now
    return links, unused
def numbered(notes, company, late):
    """The list that a company's explanation numbers count along. A late report adds statements to the run's list. Companies with a late report were
    compared again and use the new numbering. The others keep the numbering from before the late reports joined."""
    return notes if company in {d.split("_")[0] for d in late} else [x for x in notes if x["doc_id"] not in late]
def answers():
    p = os.path.join(ROOT, "data", "review", "missed_answers.json"); return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
def last_seen():
    """The checked goals that stop appearing, each with its entries and the label the project lead is asked about."""
    ids = {r["goal_id"]: r["entries"].split() for r in rows("last_seen_goals.csv")}
    return [dict(x, entries=ids[x["goal_id"]], key="seen:" + ids[x["goal_id"]][0], label=f"{x['suggested_result']} | {x['suggested_change']}") for x in json.load(open(os.path.join(ROOT, "data", "last_seen.json"), encoding="utf-8"))]
def asks(x):
    """Labels only the project lead can approve (decision 77). Goals that look met wait for a person too, in a list of their own."""
    return x["suggested_change"] == "no longer mentioned" or x["suggested_result"] in ("missed", "partly met")
def looks_met(x): return x["suggested_result"] == "met" and not asks(x)
def by_figures(e): return e["status"] == "review" and e["result"] in ("met", "partly met") and readings(e) == {e["result"]}
def approve(E, given, seen):
    """Apply the project lead's answers. A yes releases a missed label only for the entries they were shown, and never lifts a hold that has another cause.
    Returns the outcome of each checked goal that stops appearing. An answer counts only for the label that was on the page when they gave it."""
    for k, a in given.items():
        if k.startswith("seen:"): continue
        if a.get("label", "missed") != "missed":      # a met or partly met result from comparing figures (decision 80)
            for e in (E[i] for i in a["entries"] if i in E and by_figures(E[i]) and E[i]["result"] == a["label"]):
                if a["answer"] == "right": e["status"], e["status_reason"] = "released", f"the project lead approved the {a['label']} label"
                elif a["answer"] == "wrong": e["status"], e["status_reason"] = "held", "the project lead says the label needs a change"
            continue
        for i in a["entries"]:
            e = E.get(i)
            if not e or "missed" not in readings(e) or e["status_reason"].startswith("held by hand"): continue
            other = [d for d in e["disagree"] if d not in ("result", "topic", "measure") + PERSON] or len([d for d in e["disagree"] if d in ("topic", "measure")]) > 1
            if a["answer"] == "right":
                e["decided"] = "missed"
                if not other: e["status"], e["status_reason"] = "released", "the project lead approved the missed label"
            elif a["answer"] == "wrong": e["status"], e["status_reason"] = "held", "the project lead says the label needs a change"
    out = []
    for x in seen:
        a = given.get(x["key"], {}); same = a.get("label") == x["label"]
        out.append(dict(x, status="released" if same and a["answer"] == "right" else "held" if same and a["answer"] == "wrong" else "review" if asks(x) or looks_met(x) else "released"))
    return out
def join_additions(E, groups, changes):
    """Put the late statements into goals (data/additions_goals.csv) and add the changes they show (data/additions_links.csv). A row joins the goal
    that holds the entry named in `joins`, or starts a goal of its own. New goals are numbered a1, a2, ... in file order, so add new rows for a company after its old ones. Returns links that match nothing."""
    where = {i: g for g in groups for i in g["ids"]}; fresh, count, touched = {}, collections.Counter(), []
    for r in rows("additions_goals.csv"):
        i, c = r["entry_id"], E[r["entry_id"]]["company_id"]; assert i not in where, i
        if r["joins"]: g = where[r["joins"]]
        elif (c, r["goal"]) in fresh: g = fresh[c, r["goal"]]
        else: count[c] += 1; g = fresh[c, r["goal"]] = dict(id=f"{c}-a{count[c]}", company_id=c, name=r["goal"], ids=[]); groups.append(g)
        assert g["company_id"] == c, i; g["ids"].append(i); where[i] = g; E[i]["group"] = g["id"]; touched.append(g)
    for g in touched: g["ids"].sort(key=lambda i: (E[i]["period_end"], E[i]["doc_id"], E[i]["page"], i))
    by = {(l["from_id"], l["to_id"]): l for l in changes}; unused = []
    for r in rows("additions_links.csv"):
        k = r["from_id"], r["to_id"]
        if (k in by) != (r["labels"] == "removed"): unused.append(k); continue
        if k in by: changes.remove(by[k]); continue
        l = dict(from_id=k[0], to_id=k[1], labels=sorted(r["labels"].split("; ")), before=r["before"], after=r["after"], changed=[x for x in r["changed"].split("; ") if x], direction=[x for x in r["direction"].split("; ") if x],
            fix=r["reason"], explanation=None, run="additions", company_id=E[k[0]]["company_id"], waits=r["status"] == "review")
        assert E[k[1]]["company_id"] == l["company_id"], k; changes.append(l)
    return unused
def build(given=None):
    fixes = collections.defaultdict(list); holds = {h["entry_id"]: h["reason"] for h in rows("manual_holds.csv")}; E, changes, groups, notes, bad = {}, [], [], {}, []
    for f in rows("link_fixes.csv"): fixes[f["run"]].append(f)
    again = json.load(open(os.path.join(ROOT, "data", "rechecks.json"), encoding="utf-8"))
    late = collections.defaultdict(set); [late[r["run"]].add(r["doc_id"]) for r in rows("late_reports.csv")]
    for run in sorted(os.listdir(os.path.join(ROOT, "data", "runs"))):
        if run in REPLACED_RUNS or not os.path.exists(os.path.join(ROOT, "data", "runs", run, "entries.json.gz")): continue
        for e in load(f"data/runs/{run}/entries.json.gz"):
            assert e["id"] not in E, e["id"]
            if e["id"] in again: e = dict(e, second=again[e["id"]]["second"], disagree=again[e["id"]]["now"])
            E[e["id"]] = dict(e, run=run, group="")
        notes[run] = load(f"data/runs/{run}/notes.json.gz"); steps, repl = [], []
        for c, v in load(f"data/runs/{run}/changes.json.gz").items():
            for n, g in enumerate(v["groups"]):
                groups.append(dict(id=f"{c}-g{n+1}", company_id=c, name=g["name"], ids=g["ids"]))
                for i in g["ids"]: E[i]["group"] = f"{c}-g{n+1}"
            steps += v["steps"]; repl += v["replacements"]
        links, unused = fix_links(steps, repl, fixes[run]); bad += [("fix matches no link", run) + k for k in unused]
        for l in links:
            x = l.pop("explanation_id"); l["explanation"] = None
            if x and x[0] == "n" and x[1:].isdigit():
                c = E[l["from_id"]]["company_id"]; ns = numbered(notes[run], c, late[run]); q = ns[int(x[1:])] if int(x[1:]) < len(ns) else None
                if q and q["company_id"] == c and q["list"] == "notices": l["explanation"] = {k: q[k] for k in ("doc_id", "page", "quote")}
                else: bad.append(("explanation of another company", run, l["from_id"], x))
            changes.append(dict(l, run=run, company_id=E[l["from_id"]]["company_id"]))
    for e in json.load(open(os.path.join(ROOT, "data", "additions.json"), encoding="utf-8")):
        assert e["id"] not in E, e["id"]; E[e["id"]] = dict(e, run="additions", group="")
    bad += [("late link matches nothing", "additions") + k for k in join_additions(E, groups, changes)]
    for e in E.values(): e["status"], e["status_reason"] = status(e, holds)
    outcomes = approve(E, given or {}, last_seen())
    for l in changes:
        if "deadline moved" in l["labels"] and not any(d.startswith("deadline") for d in l["direction"]): l["direction"] = l["direction"] + way(E[l["from_id"]], E[l["to_id"]])
        ends = [E[l["from_id"]]["status"], E[l["to_id"]]["status"]]; l["status"] = "held" if l.pop("held_by_hand", False) or "held" in ends else "review" if l.pop("waits", False) or "review" in ends else "released"
    for g in groups:
        g["last_seen"] = next((o for o in outcomes if set(o["entries"]) & set(g["ids"])), None)
        if g["last_seen"]: g["last_seen"]["later_goals"] = list(dict.fromkeys(E[i]["group"] for i in g["last_seen"].get("later", []) if E[i]["group"] != g["id"]))
    return E, changes, groups, bad
def way(a, b):
    """Which way a deadline moved, from the years printed. Used only where the comparison step left it out."""
    from site_data import years
    x, y = years(a["deadline"]), years(b["deadline"]); return [] if not x or not y or max(x) == max(y) else ["deadline later" if max(y) > max(x) else "deadline earlier"]
def missed(E, groups):
    """One row for each goal that at least one reading calls missed. Entries the second reading does not see as a promise are left out."""
    out = []; name = {g["id"]: g["name"] for g in groups}; by = collections.defaultdict(list)
    for e in E.values():
        if "missed" in readings(e) and (e["second"] or {}).get("is_promise") and not e["status_reason"].startswith("held by hand"): by[e["group"] or e["id"]].append(e)
    for g, es in sorted(by.items()):
        es.sort(key=lambda e: (e["status"] == "held", -int(e["year_covered"][:4]), e["page"])); e = es[0]
        out.append(dict(company_id=e["company_id"], goal_id=g, goal=name.get(g, e["subject"]), both_say_missed="yes" if any(readings(x) == {"missed"} for x in es) else "no", doc_id=e["doc_id"], page=e["page"], quote=" ".join(e["quote"].split()),
            target=e["target"], deadline=e["deadline"], reported=e["result_figure"], reported_page=e["result_page"] or "not found", entries=" ".join(x["id"] for x in es)))
    return out
def compared(E, groups):
    """One row for each goal with a met or partly met result that rests on comparing figures. Both readings agree on every entry listed."""
    out = []; name = {g["id"]: g["name"] for g in groups}; by = collections.defaultdict(list)
    for e in E.values():
        if by_figures(e): by[e["group"] or e["id"], e["result"]].append(e)
    for (g, r), es in sorted(by.items()):
        es.sort(key=lambda e: (-int(e["year_covered"][:4]), e["doc_id"], e["page"])); out.append(dict(company_id=es[0]["company_id"], goal_id=g, goal=name.get(g, es[0]["subject"]), label=r, doc_id=es[0]["doc_id"], entries=" ".join(x["id"] for x in es)))
    return out
def main():
    given = answers(); E, changes, groups, bad = build(given); os.makedirs(os.path.join(ROOT, "data", "dataset"), exist_ok=True); os.makedirs(os.path.join(ROOT, "data", "review"), exist_ok=True)
    for n, x in (("entries", list(E.values())), ("changes", changes), ("groups", groups)):
        with open(os.path.join(ROOT, "data", "dataset", n + ".json.gz"), "wb") as f: f.write(gzip.compress(json.dumps(x, ensure_ascii=False).encode(), mtime=0))
    m = missed(E, groups)
    with open(os.path.join(ROOT, "data", "review", "missed.csv"), "w", newline="", encoding="utf-8") as f: w = csv.DictWriter(f, list(m[0]), lineterminator="\n"); w.writeheader(); w.writerows(m)
    n = collections.Counter(e["status"] for e in E.values()); d59 = collections.Counter(e["status_reason"] for e in E.values() if e["status_reason"].startswith("decision 59"))
    print(f"{len(E)} entries from {len({e['company_id'] for e in E.values()})} companies, {len(groups)} goals: {dict(n)}"); print("released by decision 59:", dict(d59))
    print(f"{len(changes)} changes:", dict(collections.Counter(l["status"] for l in changes)), dict(collections.Counter("; ".join(l["labels"]) for l in changes)))
    print(f"missed goals to review: {len(m)} in {len({x['company_id'] for x in m})} companies; both readings agree on {sum(x['both_say_missed'] == 'yes' for x in m)}")
    print("answers from the project lead:", dict(collections.Counter(a["answer"] for a in given.values())), "| goals that stop appearing:", dict(collections.Counter(g["last_seen"]["status"] for g in groups if g["last_seen"])))
    print("problems:", len(bad)); [print("  ", *b) for b in bad]
if __name__ == "__main__": main()
