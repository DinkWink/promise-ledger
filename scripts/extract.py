"""Read reports and build promise entries: screen pages, extract, check quotes, code again blind, compare, link years.
Usage: python scripts/extract.py RUN_NAME COMPANY_ID [COMPANY_ID ...] [--cheap]
--cheap is the scale-up method in docs/scale_plan.md. The pilot was run without it.
Reads data/documents.csv. Safe to stop and start again: finished work is never paid for twice."""
import csv, json, os, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prompts as P
import rules as R
from textmatch import norm, page_picture, pdf_pages, quote_problem
from llm import Runner, BudgetStop, make_client, ROOT
MODELS = json.load(open(os.path.join(ROOT, "config.json")))["models"]
KEEP = ("yes",)      # screening levels that go on to the stronger model; pages the screener skipped go on too
KEEP_DOC = {}      # {report id: levels} for reports that keep the setting they were first read with
FACT_FIELDS = ("target", "deadline", "baseline", "scope")

def stale(cache, pdf):
    """True if there is no saved text yet, or the PDF was saved again after the text was made (a file replaced by another language or edition)."""
    return not os.path.exists(cache) or (os.path.exists(pdf) and os.path.getmtime(pdf) > os.path.getmtime(cache))
def read_docs(companies):
    rows = [r for r in csv.DictReader(open(os.path.join(ROOT, "data", "documents.csv"), encoding="utf-8")) if r["company_id"] in companies and r["result"] == "ok"]
    docs, ends = {}, R.read_periods()
    for r in sorted(rows, key=lambda r: (r["company_id"], r["year_covered"], r["doc_id"])):
        cache = os.path.join(ROOT, "work", "text", r["doc_id"] + ".json"); pdf = os.path.join(ROOT, r["file"])
        if stale(cache, pdf):
            if any(x["doc_id"] == r["doc_id"] for x in csv.DictReader(open(os.path.join(ROOT, "data", "image_read_pages.csv"), encoding="utf-8"))): raise SystemExit(f"{r['doc_id']}: the PDF changed after its pages were read from pictures; rerun read_images first")
            os.makedirs(os.path.dirname(cache), exist_ok=True); json.dump(pdf_pages(pdf), open(cache, "w"))
        docs[r["doc_id"]] = dict(r, text=json.load(open(cache)), period_end=str(ends.get(r["doc_id"], "")))
    return docs
def head(d): return f"Company: {d['company']}\nDocument: {d['title']}\nYear this document covers: {d['year_covered']}\nPublished: {d.get('published') or 'not found'}\n" + (f"Its figures run up to: {d['period_end']}. Judge every deadline against that date.\n" if d.get("period_end") else "")
def show(d, n, mark=""): return f"<page number=\"{n}\"{mark}>\n{d['text'][n-1]}\n</page>"

def screen_requests(docs, size=10):
    out = {}
    for k, d in docs.items():
        for a in range(1, len(d["text"]) + 1, size):
            pages = [n for n in range(a, min(a + size, len(d["text"]) + 1)) if len(d["text"][n-1].strip()) >= 40]
            if pages: out[f"{k}-s{a}"] = P.ask(MODELS["screen"], P.SCREEN, head(d) + "\n".join(show(d, n) for n in pages), P.SCREEN_FMT, 4000, "low")
    return out
def flagged(docs, answers, requests):
    """A page the model skipped, or whose request failed, counts as flagged. Nothing is dropped silently."""
    said = {(i.rsplit("-s", 1)[0], p["page"]): p["level"] in KEEP_DOC.get(i.rsplit("-s", 1)[0], KEEP) for i, a in answers.items() for p in a["pages"]}
    return {k: [n for n in range(1, len(d["text"]) + 1) if len(d["text"][n-1].strip()) >= 40 and said.get((k, n), True)] for k, d in docs.items()}
def bundle(pages, size, gap):
    """Group nearby pages so they can share one request. Pages further apart than `gap` start a new group."""
    groups = []
    for n in sorted(pages):
        if groups and n - groups[-1][-1] <= gap and len(groups[-1]) < size: groups[-1].append(n)
        else: groups.append([n])
    return groups
def around(d, pages): return sorted({m for n in pages for m in (n - 1, n, n + 1) if 1 <= m <= len(d["text"])})
def extract_requests(docs, flags, size=4):
    out, rules = {}, P.EXTRACT + P.codebook(1, 2, 3, 5, 7)
    for k, pages in flags.items():
        d = docs[k]
        for g in bundle(pages, size, 2):
            body = "\n".join(show(d, n, ' use="TARGET"' if n in g else ' use="CONTEXT"') for n in around(d, g))
            out[f"{k}-x{g[0]}"] = P.ask(MODELS["extract"], rules, head(d) + body, P.EXTRACT_FMT, 12000, "medium")
    return out
def with_setting(requests, model, effort):
    return {i: dict(p, model=model, output_config=dict(p["output_config"], effort=effort)) for i, p in requests.items()}
def read_anyway(run, path=os.path.join(ROOT, "data", "read_anyway.csv")):
    return {x["request_id"] for x in csv.DictReader(open(path, encoding="utf-8")) if x["run"] == run} if os.path.exists(path) else set()
def add_skipped(run, flags, path=os.path.join(ROOT, "data", "read_anyway.csv")):
    """Add pages the page search passed over but a check found a goal on. Their rows in data/read_anyway.csv carry a page-search id such as acme_2022-s61."""
    rows = [x for x in csv.DictReader(open(path, encoding="utf-8")) if x["run"] == run and re.search(r"-s\d+$", x["request_id"])] if os.path.exists(path) else []
    for x in rows:
        k = x["request_id"].rsplit("-s", 1)[0]
        if k in flags: flags[k] = sorted(set(flags[k]) | {int(n) for n in re.findall(r"\d+", x["pages"])})
    return flags
def cheap_extract(r, docs, flags):
    """Haiku reads every flagged page first. Sonnet reads only the page groups where Haiku found a promise, or where Haiku gave no answer.
    It also reads the groups listed in data/read_anyway.csv, where a check found a goal that Haiku had passed over."""
    q = extract_requests(docs, flags); first = r.stage("gate", with_setting(q, MODELS["screen"], "medium"))
    go = {i: p for i, p in q.items() if i not in first or first[i]["promises"] or i in read_anyway(getattr(r, "run", ""))}
    return r.stage("extract", with_setting(go, MODELS["extract"], "low"))
def agrees(e, s):
    return bool(s) and s["is_promise"] and all(e[f] == s[f] for f in ("topic", "measure", "wording", "result")) and all(same(e[f], s[f]) for f in FACT_FIELDS)
def cheap_recode(r, docs, entries):
    """Haiku codes every quote blind. Sonnet codes again, also blind, each quote where Haiku does not fully agree with the first pass."""
    first = r.stage("recodeh", with_setting(recode_requests(docs, entries), MODELS["screen"], "high")); by = {x["id"]: x for a in first.values() for x in a["entries"]}
    left = [e for e in entries if not agrees(e, by.get(e["id"]))]; done = {e["id"] for e in entries} - {e["id"] for e in left}
    out = {"haiku": {"entries": [dict(x, coder="haiku") for i, x in by.items() if i in done]}}
    if left: out.update({i: {"entries": [dict(x, coder="sonnet") for x in a["entries"]]} for i, a in r.stage("recode", recode_requests(docs, left)).items()})
    return out
def late_reports(run, path=os.path.join(ROOT, "data", "late_reports.csv")):
    return {x["doc_id"] for x in csv.DictReader(open(path, encoding="utf-8")) if x["run"] == run} if os.path.exists(path) else set()
def check(docs, answers, flags, late=()):
    """The quote test from rule 1. Entries whose quote is not on the page are rejected and logged.
    Reports in `late` joined the run after others were read, so their entries are numbered last and no earlier id changes."""
    good, bad, notes = [], [], []
    for i, a in answers.items():
        k = i.rsplit("-x", 1)[0]; d = docs[k]; at = lambda n: d["text"][n-1] if 1 <= n <= len(d["text"]) else ""
        for p in a["promises"]:
            why = quote_problem(p["quote"], at(p["page"])) or ("" if p["page"] in flags[k] else "page was context only")
            r = dict(doc_id=k, company_id=d["company_id"], year_covered=d["year_covered"], **p, reject=why)
            if not why and p["result_quote"].strip().lower() != "not found":
                rw = quote_problem(p["result_quote"], at(p["result_page"]))
                if rw: r.update(result="unclear", result_basis="no result given", result_figure="not found", result_page=0, result_quote="not found", result_note="result removed: " + rw)
            (bad if why else good).append(r)
        for kind in ("too_vague", "notices"):
            for p in a[kind]:
                why = quote_problem(p["quote"], at(p["page"])); notes.append(dict(doc_id=k, company_id=d["company_id"], year_covered=d["year_covered"], list=kind, page=p["page"], quote=p["quote"], kind=p.get("kind", ""), about=p.get("about", ""), reject=why))
        notes += [dict(doc_id=k, company_id=d["company_id"], year_covered=d["year_covered"], list="odd_instructions", page=0, quote=t, kind="", about="", reject="") for t in a["odd_instructions"]]
    good.sort(key=lambda r: (r["company_id"], r["year_covered"], r["doc_id"], r["page"], r["quote"]))
    seen, uniq = set(), []
    for r in good:
        key = (r["doc_id"], r["page"], r["quote"].lower(), r["target"].lower(), r["subject"].lower())
        if key not in seen: seen.add(key); uniq.append(r)
    uniq.sort(key=lambda r: r["doc_id"] in late)
    for n, r in enumerate(uniq, 1): r["id"] = f"{r['doc_id']}-e{n:04d}"
    return uniq, bad, notes
def recode_requests(docs, entries, size=10, spread=4):
    """Up to `size` quotes from up to `spread` nearby pages share one request, so the rulebook is not sent again for every page."""
    out, rules, by = {}, P.RECODE + P.codebook(1, 2, 3, 5, 7), collections.defaultdict(lambda: collections.defaultdict(list))
    for e in entries: by[e["doc_id"]][e["page"]].append(e)
    for k, pages in by.items():
        d, chunks = docs[k], []
        for g in bundle(pages, spread, 3):
            es = [e for n in g for e in pages[n]]; chunks += [es[a:a+size] for a in range(0, len(es), size)]
        for i, es in enumerate(chunks):
            q = "\n".join(f'<quote id="{e["id"]}" page="{e["page"]}">{e["quote"]}</quote>' for e in es)
            body = "\n".join(show(d, m) for m in around(d, {e["page"] for e in es}))
            pics = [(f"Picture of page {n}:", page_picture(os.path.join(ROOT, d["file"]), n)) for n in sorted({e["page"] for e in es})] if d.get("file") else []
            out[f"{k}-r{es[0]['page']}-{i}"] = P.ask(MODELS["recode"], rules, head(d) + body + "\n\nCode these quotes:\n" + q, P.RECODE_FMT, 12000, "medium", pics)
    return out
def same(a, b):
    """Loose match for copied wording: same numbers, or one text inside the other."""
    a, b = norm(str(a)), norm(str(b)); na, nb = re.findall(r"\d+(?:\.\d+)?", a), re.findall(r"\d+(?:\.\d+)?", b)
    if (a == "not found") != (b == "not found"): return False
    small = {"the", "a", "an", "in", "of", "for", "and", "or", "our", "its", "by", "to", "across", "at", "from", "that", "are", "is", "be", "with", "which", "used", "use", "company", "group"}
    wa, wb = ({w.rstrip("s.'") for w in re.findall(r"[\w%$.']+", x)} - small for x in (a, b))
    if na and nb and not (set(na) <= set(nb) or set(nb) <= set(na)): return False                 # different numbers are always a real difference
    few = min(len(wa), len(wb))                                                                   # otherwise: 3 in 4 words of the shorter answer appear in the longer one
    return a == b or a in b or b in a or (bool(na) and na == nb) or (few > 0 and len(wa & wb) >= .75 * few)
def confirm_pictures(entries, docs, read):
    """Where the second coder's result is not in the page text, look for its numbers in the Mac's own reading of the page picture.
    read(doc_id, pages) -> {page: text}. Sets result_source to text, picture, or not confirmed."""
    need = collections.defaultdict(set)
    for e in entries:
        s = e.get("second") or {}; q, n = s.get("result_quote", "not found"), s.get("result_page", 0); d = docs[e["doc_id"]]
        if q.strip().lower() == "not found" or not 1 <= n <= len(d["text"]): e["result_source"] = "none"
        elif norm(q) in norm(d["text"][n-1]): e["result_source"] = "text"
        else: e["result_source"] = "?"; need[e["doc_id"]].add(n)
    seen = {k: read(k, sorted(v)) for k, v in need.items()}
    for e in entries:
        if e["result_source"] == "?":
            s = e["second"]; nums = re.findall(r"\d+(?:[.,]\d+)*", s["result_figure"] + " " + s["result_quote"]); t = re.findall(r"\d+(?:[.,]\d+)*", seen[e["doc_id"]].get(s["result_page"], "") + " " + docs[e["doc_id"]]["text"][s["result_page"]-1])
            e["result_source"] = "picture" if nums and set(nums) <= set(t) else "not confirmed"
def apply_dates(entries, answers, periods):
    """Judge both coders' results against the date the report's figures run up to. The AI's own label is kept in result_model."""
    second = {x["id"]: x for a in answers.values() for x in a["entries"]}
    for e in entries:
        end = periods.get(e["doc_id"]); e["result_model"] = e["result"]; e["result"], why = R.settle(e["result"], e["result_basis"], e["deadline"], end)
        e["period_end"] = str(end or "not found"); e["date_rule"] = why; s = second.get(e["id"])
        if s and "result" in s: s["result_model"] = s["result"]; s["result"], _ = R.settle(s["result"], s.get("result_basis") or e["result_basis"], e["deadline"], end)
def compare(entries, answers):
    second = {e["id"]: e for a in answers.values() for e in a["entries"]}; queue = []
    for e in entries:
        s = second.get(e["id"]); diff = []
        if not s: diff = ["no second answer"]
        elif not s["is_promise"]: diff = ["second coder says not a promise: " + s["why_not"]]
        else:
            diff = [f for f in ("topic", "measure", "wording", "result") if e[f] != s[f]] + [f for f in FACT_FIELDS if not same(e[f], s[f])]
            if e["result"] in ("met", "missed", "partly met"): diff += [f"result '{e['result']}' always needs a person"] if e["result_basis"] == "compared its figures" else []
        if e.get("date_rule"): diff = diff + ["date rule changed the result: " + e["date_rule"]]
        e["second"] = s; e["disagree"] = diff
        if diff: queue.append(e)
    return queue
def link_requests(entries, notes, tag):
    out, by = {}, collections.defaultdict(list)
    for e in sorted(entries, key=lambda e: str(e["year_covered"])): by[e["company_id"]].append(e)      # a late report sits in its own year here
    for c, es in by.items():
        lines = [json.dumps({k: e[k] for k in ("id", "year_covered", "page", "quote", "topic", "subject", "measure", "target", "deadline", "baseline", "scope", "result", "result_figure")}, ensure_ascii=False) for e in es]
        ns = [json.dumps({"id": f"n{i}", "year_covered": x["year_covered"], "kind": x["kind"], "about": x["about"], "quote": x["quote"]}, ensure_ascii=False) for i, x in enumerate(notes) if x["company_id"] == c and x["list"] == "notices" and not x["reject"]]
        out[f"{c}-{tag}"] = P.ask(MODELS["link"], P.LINK + P.codebook(3, 4, 7), "Statements:\n" + "\n".join(lines) + "\n\nNotices:\n" + "\n".join(ns), P.LINK_FMT, 40000, "medium")
    return out
def read_pictures(k, pages):
    import read_images; return read_images.read(k, pages)
def save(run, name, rows):
    path = os.path.join(ROOT, "work", "runs", run, name + ".json"); json.dump(rows, open(path, "w"), indent=1, ensure_ascii=False); return path

def main(run, companies, client=None, runner=None, say=print, cheap=False):
    r = runner or Runner(client or make_client(), run); docs = read_docs(companies)
    say(f"{len(docs)} documents, {sum(len(d['text']) for d in docs.values())} pages, cap ${r.cap:.2f}")
    q = screen_requests(docs); flags = add_skipped(run, flagged(docs, r.stage("screen", q), q)); save(run, "flags", flags)
    say(f"flagged {sum(map(len, flags.values()))} pages")
    entries, bad, notes = check(docs, cheap_extract(r, docs, flags) if cheap else r.stage("extract", extract_requests(docs, flags)), flags, late_reports(run))
    save(run, "rejected", bad); save(run, "notes", notes); say(f"{len(entries)} entries passed the quote check, {len(bad)} rejected")
    periods = R.read_periods(); again = cheap_recode(r, docs, entries) if cheap else r.stage("recode", recode_requests(docs, entries)); apply_dates(entries, again, periods); queue = compare(entries, again); confirm_pictures(entries, docs, read_pictures); save(run, "entries", entries); save(run, "review_queue", queue)
    say(f"{len(queue)} entries go to review")
    links = {t: r.stage("link" + t, link_requests(entries, notes, t)) for t in ("a", "b")}; save(run, "links", links)
    done = {c: R.tidy_links(links["a"][c + "-a"], links["b"][c + "-b"], entries, periods) for c in sorted({e["company_id"] for e in entries}) if c + "-a" in links["a"] and c + "-b" in links["b"]}; save(run, "changes", done)
    say(f"done. Total spent ${r.committed():.2f}"); return entries, queue, links
if __name__ == "__main__":
    try: main(sys.argv[1], [a for a in sys.argv[2:] if a != "--cheap"], cheap="--cheap" in sys.argv)
    except BudgetStop as e: print("BUDGET STOP:", e); sys.exit(2)
