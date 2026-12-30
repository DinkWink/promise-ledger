"""Every number in the findings, from the saved data. Rules are in docs/findings_plan.md. No AI, no cost.
Writes data/findings.json. Anything not in the plan is under "added_later"."""
import collections, json, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import combine as C, site_data as S
CHANGE = {"revised", "deadline moved", "replaced"}; DRAWS = 5000
def pct(a, b): return round(100 * a / b, 1) if b else None
def share(pairs, waiting=0, small=False):
    """pairs: (company, yes) for each case that is settled or counted as not yes. waiting: cases in the list that could still turn out yes, given as (company, 'wait')."""
    n = len(pairs); yes = sum(v is True for _, v in pairs); wait = sum(v == "wait" for _, v in pairs) + waiting; total = n + waiting
    by = collections.defaultdict(lambda: [0, 0])
    for c, v in pairs: by[c][1] += 1; by[c][0] += v is True
    out = dict(yes=yes, of=n, companies=len(by), could_be=wait)
    if n < 30 or len(by) < 10: return out      # too few for a percentage
    out.update(percent=pct(yes, n), lowest=pct(yes, total), highest=pct(yes + wait, total))
    if small: return out
    k = sorted(by); r = random.Random(20261226); got = []
    for _ in range(DRAWS):
        pick = [by[r.choice(k)] for _ in k]; got.append(sum(p[0] for p in pick) / sum(p[1] for p in pick))
    got.sort(); big = max(k, key=lambda c: (by[c][1], c)); a, b = by[big]
    out.update(range95=[round(100 * got[int(DRAWS * .025)], 1), round(100 * got[int(DRAWS * .975) - 1], 1)], without_biggest=pct(yes - a, n - b), biggest=big, biggest_cases=b,
               each_company_equal=round(100 * sum(x / y for x, y in by.values()) / len(by), 1), companies_with_any=sum(x > 0 for x, _ in by.values()))
    return out
def main():
    E, ch, GG, _ = C.build(C.answers()); d = S.load(); G = d["goals"]; group = {g["id"]: g for g in GG}; sector = {c["id"]: c["sector"] for c in d["companies"]}
    last = collections.defaultdict(str)
    for e in E.values(): last[e["company_id"]] = max(last[e["company_id"]], e["period_end"])
    real = [l for l in ch if set(l["labels"]) & CHANGE]; shown = [l for l in real if l["status"] == "released"]; co = lambda l: E[l["from_id"]]["company_id"]
    def cuts(items, key_topic, key_co, f): return dict(topic={t: share([f(x) for x in items if key_topic(x) == t], small=True) for t in ("plastic", "packaging", "waste", "water", "nature")},
                                                       sector={s: share([f(x) for x in items if sector[key_co(x)] == s], small=True) for s in ("food", "household", "retail", "clothing", "packaging")})
    out = dict(data=dict(promises=len(G), companies=len({g["company"] for g in G}), statements=len(E), statements_shown=d["totals"]["statements_shown"], reports=len({e["doc_id"] for e in E.values()}), hidden_promises=d["totals"]["hidden"],
                         companies_read=len(last), topics=collections.Counter(g["topic"] for g in G), sectors=collections.Counter(sector[g["company"]] for g in G), labels=collections.Counter(g["label"] for g in G)))
    # 1. deadline moves
    M = [l for l in shown if "deadline moved" in l["labels"]]; held = sum("deadline moved" in l["labels"] for l in real) - len(M); later = lambda l: (co(l), "deadline later" in l["direction"])
    out["q1"] = dict(later=share([later(l) for l in M], held), earlier=sum("deadline earlier" in l["direction"] for l in M), companies_later=len({co(l) for l in M if later(l)[1]}), companies_earlier=len({co(l) for l in M if not later(l)[1]}))
    shift = sorted(max(S.years(E[l["to_id"]]["deadline"])) - max(S.years(E[l["from_id"]]["deadline"])) for l in M if later(l)[1] and S.years(E[l["to_id"]]["deadline"]) and S.years(E[l["from_id"]]["deadline"]))
    out["q1"]["years_later"] = dict(collections.Counter(shift)); out["q1"]["middle_years_later"] = shift[len(shift) // 2]
    # 2. after the deadline
    P = [g for g in G if g["due"] and f"{g['due']}-12-31" <= last[g["company"]]]
    def after(g): return "result" if g["label"] in ("met", "partly met", "missed") else "replaced" if g["label"] == "replaced" else "waiting" if g["label"] == "waiting for review" else "none"
    q = dict(counts=collections.Counter(after(g) for g in P), result=share([(g["company"], True if after(g) == "result" else "wait" if after(g) == "waiting" else False) for g in P]),
             none=share([(g["company"], True if after(g) == "none" else "wait" if after(g) == "waiting" else False) for g in P]), labels=collections.Counter(g["label"] for g in P))
    q["cuts_none"] = cuts(P, lambda g: g["topic"], lambda g: g["company"], lambda g: (g["company"], True if after(g) == "none" else "wait" if after(g) == "waiting" else False))
    out["q2"] = q
    # 3. how often a promise changes
    def seen(g): return len({E[i]["period_end"][:4] for i in group[g["id"]]["ids"] if E[i]["status"] == "released"})
    mine = collections.defaultdict(list); wait = set()
    for l in real:
        g = E[l["from_id"]]["group"]
        if l["status"] == "released": mine[g] += [x for x in l["labels"] if x in CHANGE]
        else: wait.add(g)
    for g in G:
        s = group[g["id"]]["last_seen"]
        if s and s["status"] == "released": mine[g["id"]] += [x for x in S.one(s["suggested_change"]).split("; ") if x in CHANGE]
        elif s and s["status"] in ("review", "held"): wait.add(g["id"])
    B = [g for g in G if seen(g) >= 2]; f3 = lambda g: (g["company"], True if mine[g["id"]] else "wait" if g["id"] in wait else False)
    kinds = collections.Counter(x for g in B for x in set(mine[g["id"]])); det = collections.Counter(x for l in shown for x in l["changed"] if x != "deadline" or "deadline moved" in l["labels"]); way = collections.Counter(x for l in shown for x in l["direction"] if not x.startswith("deadline") or "deadline moved" in l["labels"])
    def side(a, b):      # of the changes that went one way or the other, how many went way a
        one = lambda l: a in l["direction"] and b not in l["direction"]; hit = lambda l: one(l) or b in l["direction"] and a not in l["direction"]
        return share([(co(l), one(l)) for l in shown if hit(l)], sum(hit(l) for l in real) - sum(hit(l) for l in shown))
    out["q3"] = dict(changed=share([f3(g) for g in B]), kinds=kinds, by_years_seen={k: share([f3(g) for g in B if (seen(g) == int(k[0]) if "+" not in k else seen(g) >= int(k[0]))], small=True) for k in ("2", "3", "4", "5+")},
                     details_of_shown_changes=det, directions=way, number_lower=side("number lower", "number higher"), scope_narrower=side("scope narrower", "scope wider"), cuts=cuts(B, lambda g: g["topic"], lambda g: g["company"], f3))
    # 4. does the company say why
    codes = {(r["from_id"], r["to_id"]): r for r in C.rows("change_reasons.csv")} if os.path.exists(os.path.join(C.ROOT, "data", "change_reasons.csv")) else {}
    if codes:
        assert {(l["from_id"], l["to_id"]) for l in shown} == set(codes); topic = {g["id"]: g["topic"] for g in G}; f4 = lambda l: (co(l), codes[l["from_id"], l["to_id"]]["code"] == "reason")
        R = [r for r in codes.values() if r["first_reader"]]; one = lambda k: {x: pct(sum(r[k] == x for r in R), len(R)) for x in ("reason", "announced", "silent")}
        out["q4"] = dict(readers=dict(same=sum(r["first_reader"] == r["second_reader"] for r in R), of=len(R), first=one("first_reader"), second=one("second_reader")), reason=share([f4(l) for l in shown], len(real) - len(shown)), codes=collections.Counter(r["code"] for r in codes.values()), silent=share([(co(l), codes[l["from_id"], l["to_id"]]["code"] == "silent") for l in shown], len(real) - len(shown)),
                         by_label={x: collections.Counter(codes[l["from_id"], l["to_id"]]["code"] for l in shown if x in l["labels"]) for x in sorted(CHANGE)}, cuts=cuts(shown, lambda l: topic[E[l["from_id"]]["group"]], co, f4))
    # 5. due in 2025
    Y = [{**g, "label": S.label_in(g, 2025)} for g in G if g["due"] == 2025 or 2025 in g["dues"]]; read = [g for g in Y if last[g["company"]] >= "2025-12-31"]; f5 = lambda x: lambda g: (g["company"], True if g["label"] in x else "wait" if g["label"] == "waiting for review" else False)
    out["q5"] = dict(labels=collections.Counter(g["label"] for g in Y), companies=len({g["company"] for g in Y}), met=share([f5(("met",))(g) for g in Y]), changed=share([f5(("replaced", "deadline moved", "revised"))(g) for g in Y]),
                     cuts_changed=cuts(Y, lambda g: g["topic"], lambda g: g["company"], f5(("replaced", "deadline moved", "revised"))))
    # not in the plan
    weak = {(r["from_id"], r["to_id"]) for r in C.rows("doubtful_moves.csv")}; keep = [l for l in M if (l["from_id"], l["to_id"]) not in weak]; assert len(M) - len(keep) == len(weak)
    first = {}
    for l in sorted(M, key=lambda l: E[l["to_id"]]["period_end"]): first.setdefault((co(l), E[l["to_id"]]["doc_id"], later(l)[1]), l)
    small = {(r["from_id"], r["to_id"]) for r in C.rows("small_changes.csv")}; big = collections.Counter(E[l["from_id"]]["group"] for l in shown if (l["from_id"], l["to_id"]) not in small)
    gone = {g["id"] for g in B if mine[g["id"]] and not big[g["id"]] and not (group[g["id"]]["last_seen"] or {}).get("status") == "released"}
    T = C.rows("result_search_sample.csv"); hit = sum(r["code"] in ("stated", "figure") for r in T); n = len(T); z = 1.96; mid = (hit / n + z * z / 2 / n) / (1 + z * z / n); half = z / (1 + z * z / n) * (hit / n * (1 - hit / n) / n + z * z / 4 / n / n) ** .5; none = q["counts"]["none"]
    gone_full = q["labels"]["no longer mentioned"]; rest = none - gone_full      # the sample was drawn before these were released, and each of them has had its own full check
    left = lambda x: gone_full + rest * x
    def basis(g): return "stated" if any("stated" in s["how"] for s in g["statements"] if s["result"] == g["label"]) else "figure"
    # asked for by the helper that tried to disprove the findings
    y1 = lambda i: max(S.years(E[i]["deadline"]), default=None); room = [(l, y1(l["from_id"]) - int(E[l["to_id"]]["period_end"][:4])) for l in M if y1(l["from_id"])]
    due = {k: share([later(l) for l, n in room if (n <= 1) == (k == "close")], small=True) for k in ("close", "far")}
    N = {(r["from_id"], r["to_id"]): r for r in C.rows("number_changes.csv")}; ways = [l for l in shown if ("number lower" in l["direction"]) != ("number higher" in l["direction"])]; assert {(l["from_id"], l["to_id"]) for l in ways} == set(N)
    S2 = [(l, N[l["from_id"], l["to_id"]]["settled"]) for l in ways]; easier = dict(counts=collections.Counter(s for _, s in S2), same=sum(r["first_reader"] == r["second_reader"] for r in N.values()), of=sum(bool(r["second_reader"]) for r in N.values()), one_reader=sum(not r["second_reader"] for r in N.values()), easier=share([(co(l), s == "easier") for l, s in S2 if s != "mixed"], small=True),
        lower_by_time={k: [sum("number lower" in l["direction"] for l in x), len(x)] for k in ("to 2022", "from 2023") for x in [[l for l in ways if (E[l["to_id"]]["period_end"][:4] < "2023") == (k == "to 2022")]]})
    hard = {g["id"] for g in B for l in shown if E[l["from_id"]]["group"] == g["id"] and ("number" in l["changed"] or "deadline moved" in l["labels"])}
    times = collections.Counter(E[l["from_id"]]["group"] for l in shown); times.update({g["id"]: 1 for g in B if mine[g["id"]] and not times[g["id"]]})      # a replacement found only in the last-seen check counts once
    gaps = {k: round(100 * sum(times[g["id"]] for g in x) / sum(seen(g) - 1 for g in x), 1) for k in ("2", "3", "4", "5+") for x in [[g for g in B if (seen(g) >= 5 if k == "5+" else seen(g) == int(k))]]}
    kind = {k: share([(co(l), codes[l["from_id"], l["to_id"]]["code"] == "silent") for l in shown if (("number lower" in l["direction"] or "number higher" in l["direction"] or "deadline moved" in l["labels"]) == (k == "number or deadline"))], small=True) for k in ("number or deadline", "other")}
    maybe = sum(any(E[i]["status"] != "released" and {E[i]["result"], (E[i].get("second") or {}).get("result")} & {"met", "partly met", "missed"} for i in group[g["id"]]["ids"]) or (group[g["id"]]["last_seen"] or {}).get("suggested_result") in ("met", "partly met", "missed") for g in P if after(g) == "waiting"); open_ = len(P) - q["counts"]["waiting"]
    docs = collections.defaultdict(set)
    for e in E.values(): docs[e["company_id"]].add(int(e["period_end"][:4]))
    noreport = sum(not {g["due"], g["due"] + 1} & docs[g["company"]] for g in P if after(g) == "none")
    out["added_later"] = dict(q1_by_time_left=due, q2_numbers=easier, q3_number_or_deadline=share([(g["company"], g["id"] in hard) for g in B]), q3_changes_per_100_gaps=gaps, q3_found_only_in_last_seen_check=sum(bool(mine[g["id"]]) and not any(E[l["from_id"]]["group"] == g["id"] for l in shown) for g in B), q4_silent_by_kind=kind, q2_waiting_with_a_possible_result=maybe, q2_basis={x: collections.Counter(basis(g) for g in P if g["label"] == x) for x in ("met", "partly met", "missed")}, q2_none_without_a_report=noreport, q2_search=dict(codes=collections.Counter(r["code"] for r in T), found=hit, of=n, percent=pct(hit, n), range95=[round(100 * (mid - half), 1), round(100 * (mid + half), 1)], still_none=round(left(1 - hit / n)), still_none_range=[round(left(1 - mid - half)), round(left(1 - mid + half))], still_none_percent=[pct(left(x), open_) for x in (1 - hit / n, 1 - mid - half, 1 - mid + half)]),
        q3_without_small=share([(g["company"], bool(mine[g["id"]]) and g["id"] not in gone) for g in B]), small_changes=len(small), q1_without_doubtful=share([later(l) for l in keep]), q1_one_per_report=share([later(l) for l in first.values()]), q2_label_counts_by_due_period={k: collections.Counter(after(g) for g in P if a <= g["due"] <= b) for k, a, b in (("to 2019", 2000, 2019), ("2020", 2020, 2020), ("2021-2024", 2021, 2024), ("2025", 2025, 2025))},
        q5_report_covers_end_2025=dict(of=len(read), companies=len({g["company"] for g in read}), labels=collections.Counter(g["label"] for g in read)))
    json.dump(out, open(os.path.join(C.ROOT, "data", "findings.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return out
if __name__ == "__main__": print(json.dumps(main(), indent=1, ensure_ascii=False))
