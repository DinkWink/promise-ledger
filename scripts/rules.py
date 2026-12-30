"""Date rules applied after the AI coding. They use no AI and cost nothing.
A result can't be judged before its deadline, and a change needs an order in time."""
import calendar, collections, csv, datetime as dt, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MON = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}; MON.update({m.lower(): i for i, m in enumerate(calendar.month_abbr) if m}); MON["sept"] = 9
FINAL = ("met", "missed", "partly met")

class End(dt.date):
    """The last day of a report's figures. Some companies name a fiscal year after the year it starts in, others after the year it ends in."""
    def __new__(cls, text, named_after="end"):
        d = dt.date.fromisoformat(text); o = super().__new__(cls, d.year, d.month, d.day); o.shift = 1 if named_after == "start" else 0; return o
def read_periods(path=os.path.join(ROOT, "data", "report_periods.csv")):
    if not os.path.exists(path): return {}
    return {r["doc_id"]: End(r["period_end"], r["fiscal_year_named_after"]) for r in csv.DictReader(open(path))}
def month_end(y, m): return dt.date(y, m, calendar.monthrange(y, m)[1])

def deadline_end(text, period=None):
    """Last day of a deadline as a date, or None if no date can be read. A plain year means 31 December.
    'FY25' or '2023/24' ends when the company's own year ends, so it needs the report's period end."""
    t = " ".join(str(text).lower().split())
    m = re.search(r"\b(\d{1,2})/(\d{1,2})/(20\d\d)\b", t)
    if m and int(m[1]) <= 12 and 1 <= int(m[2]) <= 31: return dt.date(int(m[3]), int(m[1]), min(int(m[2]), calendar.monthrange(int(m[3]), int(m[1]))[1]))
    f = re.search(r"\b(?:20|fy\s?)(\d\d)\s?[/–-]\s?(?:20)?(\d\d)\b", t); g = re.search(r"\b(?:fy|fiscal(?: year)?)\s?(?:20)?(\d\d)\b", t)
    if f or g:
        if f and int(f[2]) != int(f[1]) + 1: return dt.date(2000 + int(f[2]), 12, 31) if int(f[2]) > int(f[1]) else None
        return month_end(2000 + (int(f[2]) if f else int(g[1]) + getattr(period, "shift", 0)), period.month) if period else None
    ys = [int(y) for y in re.findall(r"\b(20[0-6]\d)\b", t)]
    if not ys: return None
    y = max(ys); m = re.search(r"\b(" + "|".join(sorted(MON, key=len, reverse=True)) + r")\b\.?\s*(\d{1,2})?(?:st|nd|rd|th)?,?\s*(?:of )?" + str(y), t)
    if m:
        k = MON[m[1]]; return dt.date(y, k, min(int(m[2]), calendar.monthrange(y, k)[1])) if m[2] and int(m[2]) else month_end(y, k)
    if re.search(r"\bearly\b", t): return dt.date(y, 4, 30)
    return dt.date(y, 12, 31)

def settle(result, basis, deadline, period):
    """Returns (result, reason). The reason is empty when the label stands."""
    if not period: return result, ""
    d = deadline_end(deadline, period); period_7 = dt.date.fromordinal(period.toordinal() + 7)     # some fiscal years end a few days before the month does
    repeats = re.search(r"\b(each|every|per) year|annual", str(deadline).lower())
    if result in FINAL and basis == "compared its figures":
        if d and d > period_7: return "in progress", f"the report ends {period}, before the deadline"
        if not d and not repeats: return "unclear", "no deadline, and the company has not said it is done"
    if result == "in progress" and d and d <= period_7: return "unclear", f"the deadline passed before the report ends ({period}), so 'in progress' can't be right"
    return result, ""

def tidy_links(a, b, entries, periods):
    """Keep a change only if both linking runs found it and its order in time is possible. Everything else goes to a person."""
    e = {x["id"]: x for x in entries}; doc = lambda i: e[i]["doc_id"]; when = lambda i: periods.get(doc(i))
    group = {}
    for g in a["groups"]:
        for i in g["ids"]: group[i] = set(g["ids"])
    near = lambda i: group.get(i, {i})
    steps, repl, doubt = [], [], [dict(ids=u["ids"], reason=u["reason"]) for u in a["unsure"]]
    def no(i, j, why): doubt.append(dict(ids=[i, j], reason=why))
    for s in a["steps"]:
        i, j = s["from_id"], s["to_id"]
        twin = any(doc(t["from_id"]) == doc(i) and doc(t["to_id"]) == doc(j) and t["from_id"] in near(i) and t["to_id"] in near(j) | near(i) and set(t["labels"]) & set(s["labels"]) for t in b["steps"])
        if not twin: no(i, j, "only one of the two linking runs found this change")
        elif when(i) and when(j) and when(i) > when(j): no(i, j, "the newer wording comes from an older report")
        else: steps.append(s)
    for s in a["replacements"]:
        i, j = s["old_id"], s["new_id"]; kind = s["kind"]
        if not any(t["old_id"] in near(i) and t["new_id"] in near(j) for t in b["replacements"]): no(i, j, "only one of the two linking runs found this link"); continue
        d = deadline_end(e[i]["deadline"], when(i)); last = [w for w in map(when, near(i)) if w]; first = [w for w in map(when, near(j)) if w]
        if kind == "replaced" and d and when(j) and d <= when(j): kind = "followed by"                   # the old goal had run its course
        if kind == "replaced" and last and first and max(last) > min(first): no(i, j, "the old goal is still in reports after the new one appears"); continue
        repl.append(dict(s, kind=kind))
    return dict(groups=a["groups"], steps=steps, replacements=repl, unsure=doubt)
