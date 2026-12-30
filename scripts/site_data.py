"""Choose what the website may show and give every goal one chart label. Used by scripts/build_site.py. No AI, no cost.
Only released statements and changes are shown. Anything not approved, or held back, is counted but its suggested label never leaves this file."""
import collections, csv, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import combine as C
FINAL = ("met", "partly met", "missed")
LABELS = ("met", "partly met", "missed", "replaced", "no longer mentioned", "deadline moved", "revised", "in progress", "unclear", "waiting for review")
HYPHEN = set("""2025 assessment based brand caught certified consumer conversion custody derived disposal distressed diversion efficiency free hazardous impact made owned positive practice raised
    recyclable refillable related renewable risk sourced stable stressed to use waste""".split())
def mend(s):
    """Some PDFs leave a hidden mark (U+FFFE) where a printed line ended in a hyphen. Keep the hyphen in words such as water-stressed and join words that were only split to fit the line."""
    def at(m): r = m[2].lower(); return m[1] + ("- " if r in ("and", "or") else "-" if r in HYPHEN or m[1].lower() == "non" else "") + m[2]
    return re.sub(r"(\w*)\ufffe(\w*)", at, s).replace("\xad", "")
def one(s): return mend(" ".join(str(s or "").split()))
def none(s): return one(s).lower() in ("", "not found", "none")
def years(s):
    """Every year in a deadline, also when written FY2040 or FY20. A year in brackets is a side note, unless it is the only one."""
    s = one(s); s = re.sub(r"\([^)]*\)", " ", s) if re.search(r"\d", re.sub(r"\([^)]*\)", "", s)) else s
    s = re.sub(r"\b20(\d\d)/(\d\d)\b", r"20\2", s)      # 2024/25 ends in 2025
    return [int(y) for y in re.findall(r"(?<!\d)20[0-5]\d(?!\d)", s)] or [2000 + int(y) for y in re.findall(r"\bFY? ?'?([1-5]\d)\b", s)]
def label_year(lab, es, dues, due):
    """The deadline a missed or partly met label is about, if the promise has since been given a later one (decision 123). Otherwise 0."""
    e = result(es)[1] if lab in ("missed", "partly met") else None; old = [d for d in dues if e and d <= int(e["period_end"][:4])]
    return max(old) if old and max(old) < due else 0
def label_in(g, year):
    """The label for a count of promises due in one year. A miss of an earlier deadline is not a miss of this one."""
    return "deadline moved" if g["label_year"] and g["label_year"] < year else g["label"]
def order(e): return e["period_end"], e["doc_id"], e["page"], e["id"]
def result(es):
    """(label, entry) from the latest period with an outcome. 'waiting for review' if nothing from that period is released, or if a reading of a
    statement that is not released gives another outcome. A held statement that only repeats the released outcome does not block it (decision 118)."""
    has = [e for e in es if set(FINAL) & C.readings(e) and not e["status_reason"].startswith("held by hand")]
    if not has: return "", None
    last = max(e["period_end"] for e in has); now = [e for e in has if e["period_end"] == last]
    rel = [e for e in now if e["status"] == "released"]; got = {e["result"] for e in rel} & set(FINAL)
    if len(got) != 1 or any(e["status"] == "review" or C.readings(e) & set(FINAL) - got for e in now): return "waiting for review", None
    return got.pop(), max(rel, key=order)
def label(es, out, seen):
    """The one label used in charts (codebook section 3). out: every change that starts at a statement of this goal."""
    r, e = result(es); s = seen or {}
    if s.get("status") in ("review", "held"): return "waiting for review", None
    if r: return r, e
    if s.get("suggested_result") in FINAL: return s["suggested_result"], None      # only after the approval, because it is released
    parts = {p for l in out if l["status"] == "released" for p in l["labels"]} | set(one(s.get("suggested_change")).split("; "))
    for x in ("replaced", "no longer mentioned", "deadline moved", "revised"):
        if x in parts: return x, None
    if any(l["status"] != "released" and set(l["labels"]) & {"replaced", "deadline moved", "revised"} for l in out): return "waiting for review", None
    if s: return ("in progress" if s["suggested_result"] == "in progress" else "unclear"), None
    last = [e for e in es if e["status"] == "released"]; top = max(e["period_end"] for e in last)
    return ("in progress" if any(e["result"] == "in progress" for e in last if e["period_end"] == top) else "unclear"), None
def near(q): return one(q).lower().rstrip(". ")
def waiting_results(E):
    """The result quotes of every possible miss that is not released, by company. A note beside another goal must not give them away."""
    out = collections.defaultdict(set)
    for e in E.values():
        if e["status"] != "released" and "missed" in C.readings(e) and len(near(e["result_quote"])) > 12: out[e["company_id"]].add(near(e["result_quote"]))
    return out
def gives_away(q, waiting): q = near(q); return len(q) > 12 and any(q in w or w in q for w in waiting)
WHY_UNCLEAR = {"nodate": "No dated deadline was found.", "passed": "The deadline passed and no clear result was found.", "ahead": "The goal stopped appearing before its deadline."}
def load():
    """Everything the website may show, as plain dictionaries. Held and waiting statements are only counted."""
    E, ch, G, _ = C.build(C.answers())
    docs = {}
    for name in ("check_documents.csv", "documents.csv", "report_links.csv"):      # the later file wins
        for r in C.rows(name): docs[r["doc_id"]] = {**docs.get(r["doc_id"], {}), **{k: v for k, v in r.items() if v}}
    readable = {(r["entry_id"], r["field"]): r["readable_text"] for r in C.rows("readable_quotes.csv")}
    notes = collections.defaultdict(list)
    if os.path.exists(os.path.join(C.ROOT, "data", "site_notes.csv")):
        for r in C.rows("site_notes.csv"): notes[r["entry_id"]].append(r)
    out = collections.defaultdict(list); last = collections.defaultdict(str); tracing = {r["entry_id"] for r in C.rows("tracing_goals.csv")}; standards = {r["entry_id"]: r for r in C.rows("sourcing_standards.csv")}
    for l in ch: out[E[l["from_id"]]["group"]].append(l)
    for e in E.values(): last[e["company_id"]] = max(last[e["company_id"]], e["period_end"])
    reasons = {(r["from_id"], r["to_id"]): r for r in C.rows("change_reasons.csv")}      # every shown change, sorted by two readers (decision 101)
    def cite(doc_id, page): d = docs[doc_id]; return dict(doc=doc_id, title=one(d["title"]), covers=one(d.get("year_covered")), page=page, url=one(d["url"]) + f"#page={page}")
    def quote(e, field="quote"): return one(readable.get((e["id"], field)) or e[field])
    def standard(g):
        """Whose standard decides what counts as responsibly or sustainably sourced, for the overall sourcing goals."""
        r = next((standards[i] for i in g["ids"] if i in standards), None)
        return r and dict(whose=r["whose"], named=one(r["named"]), note=one(r["note"]), quote=one(r["quote"]), source=cite(r["doc_id"], int(r["page"])) if r["page"] else None)
    wait = waiting_results(E); held_notes = collections.defaultdict(list)
    for r in C.rows("held_site_notes.csv"): held_notes[r["goal_id"]].append(r)
    def open_note(g, v): return not gives_away(v["quote"], wait[g["company_id"]]) and not any(r["part"] == "quote" and one(v["quote"]).startswith(r["starts"]) for r in held_notes[g["id"]])
    goals = []
    for g in G:
        es = [E[i] for i in g["ids"]]; rel = sorted((e for e in es if e["status"] == "released"), key=order)
        if not rel: continue
        lab, why_e = label(es, out[g["id"]], g["last_seen"]); s = g["last_seen"] if (g["last_seen"] or {}).get("status") == "released" else None
        dated = [e for e in rel if years(e["deadline"])]; due = max(years(dated[-1]["deadline"])) if dated else 0
        over = bool(due) and f"{due}-12-31" <= last[g["company_id"]]
        if lab == "in progress" and over: lab = "unclear"      # codebook: the deadline passed with no clear result
        states = []
        for e in rel:
            x = dict(id=e["id"], quote=quote(e), source=cite(e["doc_id"], e["page"]), target=one(e["target"]), deadline=one(e["deadline"]), baseline=one(e["baseline"]), scope=one(e["scope"]),
                     measure="unclear" if "measure" in e["disagree"] else e["measure"], shared=bool(e["shared_pledge"]), result="", same=[])
            if e["result"] in FINAL: x.update(result=e["result"], how=e["result_basis"], figure=one(e["result_figure"]), rquote="" if none(e["result_quote"]) else quote(e, "result_quote"), rsource=cite(e["doc_id"], e["result_page"] or e["page"]))
            twin = next((y for y in states if y["quote"].lower().rstrip(". ") == x["quote"].lower().rstrip(". ") and y["deadline"] == x["deadline"] and not x["result"]), None)
            if twin: twin["same"].append(x["source"])
            else: states.append(x)
        changes = []
        for l in out[g["id"]]:
            if l["status"] != "released": continue
            a, b = E[l["from_id"]], E[l["to_id"]]; assert a["status"] == b["status"] == "released", l
            r = reasons.get((a["id"], b["id"])); x = l["explanation"] if not r else r if r["quote"] else None; ya, yb = years(a["deadline"]), years(b["deadline"])
            changes.append(dict(labels=l["labels"], direction=[d for d in l["direction"] if d != "can't be compared"], from_id=a["id"], to_id=b["id"], to_goal=b["group"], before=quote(a), after=quote(b), frm=cite(a["doc_id"], a["page"]), to=cite(b["doc_id"], b["page"]),
                details=[(n, one(a[k]), one(b[k])) for n, k in (("Number", "target"), ("Deadline", "deadline"), ("Baseline", "baseline")) if one(a[k]).lower() != one(b[k]).lower() and not none(a[k]) and not none(b[k])],
                year_from=max(ya) if ya else 0, year_to=max(yb) if yb else 0, says=r["code"] if r else "not checked", explanation=dict(quote=one(x["quote"]), source=cite(x["doc_id"], int(x["page"])) if x["doc_id"] else dict(url=x["url"], title="The company’s website", covers="", page=None)) if x else None))
        seen = None
        if s:
            ev, web = [v for v in s["evidence"] if open_note(g, v)], [v for v in s["web"] if open_note(g, v)]; why_s = one(s["why"])
            for r in held_notes[g["id"]]:
                if r["part"] == "why": assert why_s.startswith(r["starts"]), r; why_s = r["use_instead"]
            seen = dict(why=why_s, gap=one(s["gap"]), change=s["suggested_change"], later=s["later_goals"], waiting=len(s["evidence"]) + len(s["web"]) - len(ev) - len(web), evidence=[dict(quote=one(v["quote"]), shows=one(v["shows"]), source=cite(v["doc_id"], v["page"])) for v in ev], web=[dict(quote=one(v["quote"]), shows=one(v["shows"]), url=v["url"]) for v in web])
        topics = list(dict.fromkeys([collections.Counter(e["topic"] for e in rel).most_common(1)[0][0]] + [(e.get("second") or {}).get("topic") for e in rel if "topic" in e["disagree"]]))
        dues = sorted({max(years(e["deadline"])) for e in dated})
        why = "" if lab != "unclear" else (seen["why"] if seen and seen["why"] else WHY_UNCLEAR["nodate" if not due else "passed" if over else "ahead"])
        goals.append(dict(id=g["id"], company=g["company_id"], name=one(g["name"]), topic=topics[0], topics=[t for t in topics if t and t != "none"], label=lab, why=why, due=due, due_text=one(dated[-1]["deadline"]) if dated else "", dues=dues, label_year=label_year(lab, es, dues, due),
            first=one(rel[0]["year_covered"]), last=one(rel[-1]["year_covered"]), statements=states, changes=changes, seen=seen, notes=[dict(text=n["note"], source=cite(n["doc_id"], int(n["page"])), quote=n["quote"]) for e in rel for n in notes[e["id"]]], hidden=len(es) - len(rel), tracing=bool(tracing & set(g["ids"])), standard=standard(g)))
    runs = collections.defaultdict(set)
    for e in E.values(): runs[e["company_id"]].add("plan" if e["run"].startswith("plan") else "additions" if e["run"] == "additions" else "paid")
    by_name = {}
    for r in C.rows("documents.csv"): by_name.setdefault(r["company"], r["company_id"])
    cover = {r["company"]: r for r in C.rows("coverage.csv")}; pages = collections.defaultdict(list)
    for r in C.rows("goals_pages.csv"): pages[r["company_id"]].append(r)
    events = collections.defaultdict(list)
    for r in sorted(C.rows("company_events.csv"), key=lambda r: int(r["year"] if r["year"].isdigit() else re.search(r"_(\d{4})", r["doc_id"])[1])):      # an undated event goes by its report
        events[r["company_id"]].append(dict(year=r["year"], kind=r["kind"], event=one(r["event"]), quote=one(r["quote"]), source=cite(r["doc_id"], int(r["page"])), affects=one(r["affects"]), aquote=one(r["affects_quote"]), asource=cite(r["affects_doc_id"], int(r["affects_page"])) if r["affects_quote"] else None))
    companies = []
    for r in C.rows("company_list.csv"):
        i = by_name.get(r["company"]) or re.sub(r"\W", "", r["company"].split("(")[0].lower()); c = cover[r["company"]]; every = [g for g in G if g["company_id"] == i]
        ds = sorted((d for d in docs.values() if d.get("company_id") == i and d.get("result") == "ok" and d.get("url")), key=lambda d: (d["year_covered"], d["doc_id"]))
        companies.append(dict(id=i, name=r["company"], sector=r["sector"], country=r["country"], goals=len(every), statements=sum(len(g["ids"]) for g in every), read="paid" if runs[i] & {"paid"} else "plan" if runs[i] else "", both={"paid", "plan"} <= runs[i],
            gap=one(c["reason"]), docs=[dict(title=one(d["title"]), covers=d["year_covered"], url=d["url"], pages=d.get("pages", ""), retrieved=d.get("retrieved", "")) for d in ds], pages=pages[i], events=events[i]))
    st = collections.Counter(e["status"] for e in E.values()); moved = [l for l in ch if "deadline moved" in l["labels"]]
    joined = {i for g in G for i in g["ids"]}; seen_ids = sum(e["status"] == "released" and e["id"] in joined for e in E.values())
    totals = dict(statements=len(E), statements_shown=seen_ids, unmatched=st["released"] - seen_ids, released=st["released"], review=st["review"], held=st["held"], sorting=sum(e["status_reason"].startswith("decision 59") for e in E.values() if e["status"] == "released"), goals=len(G), shown=len(goals), hidden=len(G) - len(goals),
        changes=len(ch), changes_shown=sum(l["status"] == "released" for l in ch), moved=len(moved), moved_shown=sum(l["status"] == "released" for l in moved), moved_waiting=sum(l["status"] != "released" for l in moved), documents=len({e["doc_id"] for e in E.values()}))
    return dict(goals=goals, companies=companies, totals=totals)
if __name__ == "__main__":
    d = load(); print(json.dumps(d["totals"])); print(collections.Counter(g["label"] for g in d["goals"]).most_common()); print(len(d["companies"]), sum(bool(c["goals"]) for c in d["companies"]), [c["id"] for c in d["companies"] if not c["docs"]])
    print([ (c["id"],c["read"],c["both"]) for c in d["companies"]])
