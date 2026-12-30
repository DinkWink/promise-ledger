"""Build the website into site/public from the released part of the dataset. Usage: .venv/bin/python scripts/build_site.py
Plain HTML, CSS and a little JavaScript. No AI, no cost, nothing is published by this script."""
import collections, csv, difflib, html, json, os, re, shutil, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_data as S, site_updates as W, text_edits as T_
from combine import ROOT
SRC, OUT = os.path.join(ROOT, "site", "src"), os.path.join(ROOT, "site", "public")
TOPICS = ("plastic", "packaging", "waste", "water", "nature")
SECTORS = {"food": "Food and drink", "household": "Household and beauty", "retail": "Retail", "clothing": "Clothing", "packaging": "Packaging makers"}
MEANING = {"met": "The company says it met the promise, or its own figure reaches the goal.", "partly met": "The company says it was partly met, or only some of its parts were.", "missed": "The company says it fell short, or its own figure for the deadline does.",
    "replaced": "The company retired it, or a new promise took its place.", "no longer mentioned": "It stopped appearing, and no explanation was found in a full check.", "deadline moved": "Same promise, new date.", "revised": "The number, starting year or scope changed.",
    "in progress": "The deadline was still ahead in the last report we read.", "unclear": "No dated deadline, or no clear result after it passed.", "waiting for review": "The two readings disagree or the evidence is thin, so it has no label yet."}
ICON = {"met": '<circle cx="10" cy="10" r="8.5" fill="currentColor"/><path d="m6.2 10.3 2.6 2.6 5-5.4" stroke="var(--on)"/>', "partly met": '<circle cx="10" cy="10" r="8"/><path d="M10 2a8 8 0 0 1 0 16z" fill="currentColor"/>', "missed": '<circle cx="10" cy="10" r="8"/><path d="M6 10h8"/>',
    "replaced": '<path d="M3 7h13m-3.5-3.5L16 7l-3.500 3.500M17 13H4m3.500-3.500L4 13l3.500 3.500"/>', "no longer mentioned": '<circle cx="10" cy="10" r="8" stroke-dasharray="3 3.280"/>', "deadline moved": '<path d="M2.500 10h11m-4-4 4 4-4 4M17.500 4v12"/>', "revised": '<path d="M3 6h14M3 14h7m2.500 2.500 4.500-4.500"/>',
    "in progress": '<circle cx="10" cy="10" r="8"/><path d="M10 5.500V10l3 2"/>', "unclear": '<circle cx="10" cy="10" r="8"/><path d="M8 8.200a2 2 0 1 1 2.800 1.900c-.5.300-.8.600-.8 1.300m0 2.400v.1"/>', "waiting for review": '<path d="M7 4v12M13 4v12"/>'}
YEAR = {"not found": "No date", "planned": "Planned"}      # events whose report gives no year
WHOSE = {"company": "The company’s own standard.", "outside": "Outside standards that the company names.", "both": "Either the company’s own standard or an outside one.", "not found": "Not found. No page we read says whose standard decides what counts."}
h = lambda s: html.escape(str(s), quote=True)
def own(s):
    """Our own notes, with curly quotation marks. Words quoted inside them stay as they are."""
    return "".join(f"“{h(x)}”" if i % 2 else h(re.sub(r"(?<=\w)'(?=\w|\s)", "’", x)) for i, x in enumerate(str(s).split('"'))) if str(s).count('"') % 2 == 0 else h(s)
def icon(l): return f'<svg class="i" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true"><use href="#i-{l.replace(" ", "-")}"/></svg>'
SPRITE = '<svg width="0" height="0" class="sprite" aria-hidden="true">' + "".join(f'<symbol id="i-{k.replace(" ", "-")}" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{v}</symbol>' for k, v in ICON.items()) + "</svg>"
def tag(l): return f'<span class="tag">{icon(l)}{h(l[0].upper() + l[1:])}</span>'
def num(n): return f"{n:,}"
def sw(x): return f'<i class="sw t-{x}"></i>'
KEY = '<ul class="topics" aria-label="Topic colors">' + "".join(f"<li>{sw(t)}{t.capitalize()}</li>" for t in TOPICS) + "</ul>"
def plural(n, one, many=None): return f"{num(n)} {one if n == 1 else many or one + 's'}"
def src(s, short=False): return f'<a class="src" href="{h(s["url"])}" rel="noopener">{h(s["covers"] if short else s["title"] + (", " + s["covers"] if s["covers"] not in s["title"] else ""))}{f", p. {s['page']}" if s["page"] else ""}</a>'
def corrections(repo):
    """Where readers report mistakes. repo is "owner/name" from site/settings.json, or empty until the project lead gives it."""
    if not repo: return "<p>Send the company, the promise and the page that shows the mistake. <strong>The link for corrections will be added here before the site is published.</strong></p>"
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+", repo): raise ValueError("github_repo must look like owner/name")
    u = f"https://github.com/{repo}/issues"; return f'<p><a href="{u}/new?template=correction.yml">Fill in the correction form on GitHub</a>. It asks for the company, the promise and the report page that shows the mistake. You need a free GitHub account, and your report will be public.</p><p>You can also <a href="{u}">see what others have reported</a>.</p>'
def roll(s):
    """Wrap each word so it can roll into place. The words and spaces stay as ordinary text."""
    return " ".join(f'<span class="w"><span style="--i:{i}">{w}</span></span>' for i, w in enumerate(s.split(" ")))
def digits(a, b): return "".join(x if x == y else f'<span class="dg"><span><i>{x}</i><i>{y}</i></span></span>' for x, y in zip(str(a), str(b)))
SITE = (lambda o, p: f"https://{o}.github.io/{p}/")(*json.load(open(os.path.join(ROOT, "site", "settings.json"), encoding="utf-8"))["github_repo"].split("/"))      # link previews need a full address
EDITS, USED, PLAIN = T_.load(), set(), os.path.join(ROOT, "work", "plain_pages"); KEEP = "--keep-plain" in sys.argv
def page(title, body, path, here="", desc="", head=""):
    up = "../" * path.count("/"); nav = "".join(f'<li><a href="{up}{u}"{" aria-current=page" if here == u else ""}>{t}</a></li>' for u, t in (("explore.html", "Explore"), ("2025.html", "Due 2025"), ("updates.html", "Updates"), ("ask.html", "Ask"), ("method.html", "Method")))
    text = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{h(title)}</title>
<meta name="description" content="{h(desc)}"><meta name="theme-color" content="#eef3f6"><meta name="robots" content="noindex"><link rel="icon" href="{up}icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="{up}touch.png">
<meta property="og:site_name" content="Promise Ledger"><meta property="og:type" content="website"><meta property="og:title" content="{h(title)}"><meta property="og:description" content="{h(desc)}"><meta property="og:url" content="{SITE}{"" if path == "index.html" else path}"><meta property="og:image" content="{SITE}share.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="Promise Ledger: what large companies promised, and what they reported later"><meta name="twitter:card" content="summary_large_image">
<link rel="preload" href="{up}fonts/public-sans.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{up}style.css"><script src="{up}site.js" defer></script>{head}</head>
<body data-up="{up}">{SPRITE}<a class="skip" href="#main">Skip to the content</a>
<header class="top"><div class="wrap bar"><a class="mark" translate="no" href="{up}index.html">Promise Ledger</a><nav aria-label="Main"><ul>{nav}</ul></nav></div></header>
<main id="main" tabindex="-1">{body}</main>
<footer><div class="wrap foot"><p>Promise Ledger records what companies wrote in their own reports. It is a project by Daniel Kim. No person has measured how accurate it is. <a href="{up}method.html#accuracy">What we checked</a></p><p>The logos belong to the companies and only show who is who. No company runs or endorses this site.</p><p>Found a mistake? <a href="{up}method.html#corrections">Report a correction</a></p></div></footer></body></html>'''
    def put(folder, t): p = os.path.join(folder, path); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w", encoding="utf-8").write(t)
    if not KEEP: put(PLAIN, text)
    text = T_.apply(text, EDITS, up, USED)      # PLAIN keeps the pages as the scripts word them, for scripts/edit_text.py
    if 'class="toc"' in text:
        for a, b in re.findall(r'<h2 id="(\w+)">(.*?)</h2>', text): text = re.sub(rf'(<li><a href="#{a}">).*?(</a></li>)', lambda m: m[1] + b + m[2], text)
    text = re.sub(r"<h1>([^<]+)</h1>", lambda m: f"<h1>{roll(m[1])}</h1>", text)
    if path == "index.html": text = re.sub(r"<h2>([^<]+)</h2>", lambda m: f'<h2 class="up">{roll(m[1])}</h2>', text)
    put(OUT, text)
def marked(a, b):
    """Both quotes with the words that differ marked. Quotes with little in common are left unmarked."""
    x, y = a.split(), b.split(); key = lambda w: w.lower().strip('.,;:“”"()'); m = difflib.SequenceMatcher(None, [key(w) for w in x], [key(w) for w in y], autojunk=False)
    if m.ratio() < .45: return h(a), h(b)
    L, R = [], []
    for op, i, j, k, l in m.get_opcodes():
        s, t = h(" ".join(x[i:j])), h(" ".join(y[k:l]))
        if op == "equal": L.append(s); R.append(t); continue
        if s: L.append(f"<del>{s}</del>")
        if t: R.append(f"<ins>{t}</ins>")
    return " ".join(L), " ".join(R)
SAYS = {"announced": "The company announced the change. We found no reason for it"}
def compare(c):
    a, b = marked(c["before"], c["after"]); x = c["explanation"]
    dig = lambda s: re.findall(r"\d[\d.,]*", s)
    d = "".join(f"<div><dt>{n}</dt><dd>{h(p)} <span class=\"to\">to</span> {h(q)}</dd></div>" for n, p, q in c["details"] if dig(p) != dig(q))
    return f'''<div class="cmp"><figure class="was"><figcaption>Before</figcaption><blockquote>{a}</blockquote>{src(c["frm"])}</figure><figure class="now"><figcaption>After</figcaption><blockquote>{b}</blockquote>{src(c["to"])}</figure></div>
{f'<dl class="det">{d}</dl>' if d else ""}<p class="why">{f"{SAYS.get(c['says'], 'The company’s explanation')}: “{h(x['quote'])}” {src(x['source'])}" if x else "We found no explanation in the documents we checked."}</p>'''
def goal(g, names):
    li, top, group = [], "", None
    def reading(s): return f'''<div class="res">{tag(s["result"])}<p>{f'“{h(s["rquote"])}” ' if s["rquote"] else ""}{src(s["rsource"])}</p><p class="how">{"The company stated this." if "stated" in s["how"] else "We compared the company’s figures."}</p></div>'''
    best = next((s for s in reversed(g["statements"]) if s["result"] and s["result"] == g["label"]), None)
    if best: top = reading(best)
    for s in g["statements"]:
        same = f'<p class="same">Same wording in {", ".join(src(x, True) for x in s["same"])}</p>' if s["same"] else ""
        due = "" if S.none(s["deadline"]) else f'<span class="due">Due: {h(s["deadline"])}</span>'
        res = reading(s) if s["result"] and s is not best else ""
        key = s["source"]["covers"], S.years(s["deadline"]); said = f'<div class="said"><blockquote>{h(s["quote"])}</blockquote><p class="meta">{src(s["source"])}{due}{"<span>Shared pledge</span>" if s["shared"] else ""}</p>{same}</div>{res}'
        if group and group["key"] == key: group["more"].append(said)
        else: group = dict(key=key, year=key[0], first=said, more=[]); li.append(group)
    li = [f'<li><span class="yr">{h(x["year"])}</span><div>{x["first"]}{f"""<details class="more"><summary>{plural(len(x["more"]), "more mention")} for {h(x["year"])}</summary>{"".join(x["more"])}</details>""" if x["more"] else ""}</div></li>' for x in li]
    ch = "".join(f'<section class="chg"><h3>{" ".join(tag(l) if l in ICON else "<span class=tag>Followed by a new promise</span>" for l in c["labels"])}</h3>{compare(c)}{next_goal(c["to_goal"], g, names)}</section>' for c in g["changes"])
    e = g["seen"]; ev = ""
    if e:
        q = "".join(f'<li>“{h(v["quote"])}” {src(v["source"])}</li>' for v in e["evidence"]) + "".join(f'<li>“{h(v["quote"])}” <a class="src" href="{h(v["url"])}" rel="noopener">Company web page</a></li>' for v in e["web"])
        ev = f'<section class="chg"><h3>After it last appeared</h3><p>{own(e["why"])}</p>{f"<p>{own(e['gap'])}</p>" if e["gap"] else ""}{f"<ul class=ev>{q}</ul>" if q else ""}{"<p>A later report says something else that is not shown, because the two readings of it disagreed.</p>" if e["waiting"] else ""}{"".join(next_goal(x, g, names) for x in e["later"])}</section>'
    nt = "".join(f'<section class="chg"><h3>A note on this label</h3><p>{own(n["text"])}</p><p>“{h(n["quote"])}” {src(n["source"])}</p></section>' for n in g["notes"])
    st = g["standard"]; kind = '<p class="kind">This is a tracing goal. It is about knowing where a material comes from, and it does not say how the material is produced.</p>' if g["tracing"] else ""
    if st: nt = f'''<section class="chg"><h3>Whose standard counts?</h3><p>{WHOSE[st["whose"]]}{" " + own(st["note"]) if st["whose"] != "not found" else ""}</p>{f"<p>“{h(st['quote'])}” {src(st['source'])}</p>" if st["quote"] else ""}</section>''' + nt
    why = f'<p class="sum">{own(g["why"] or MEANING[g["label"]])}</p>' if not (top or g["changes"] or e and g["label"] in ("unclear", "replaced")) else ""
    newer = f'<p class="sum">“{g["label"].capitalize()}” is about the {g["label_year"]} deadline. The latest date given for this promise is {g["due"]}.</p>' if g["label_year"] else ""
    hid = f'<p class="hid">{plural(g["hidden"], "more statement")} about this promise {"is" if g["hidden"] == 1 else "are"} not shown, because the two readings disagreed or a page was unclear.</p>' if g["hidden"] else ""
    return f'<details class="goal" id="{g["id"]}" data-l="{h(g["label"])}" data-t="{h(" ".join(g["topics"]))}"><summary>{tag(g["label"])}<span class="gn">{h(g["name"])}{" <small>Tracing goal</small>" if g["tracing"] else ""}</span><span class="gd">{g["label_year"] or g["due"] or "No date"}</span></summary><div class="in">{kind}{why}{newer}{top}{ch}{ev}{nt}<h3 class="all">{"Every mention we can show" if len(li) > 1 else "What it said"}</h3><ol class="line">{"".join(li)}</ol>{hid}</div></details>'
def next_goal(i, g, names): return f'<p>The next promise: <a href="#{i}">{h(names[i][1])}</a></p>' if i != g["id"] and i in names and names[i][0] == g["company"] else ""
def rail(moves, names, w, ht, step, small):
    """Each moved deadline is one line from its first date (top) to its new date (bottom)."""
    lo, hi = 2016, 2041; X = lambda y: 24 + (y - lo) / (hi - lo) * (w - 48); top, bot = 46, ht - 46; gap = 1.9 if small else 3.6; out = []
    ms = sorted(moves, key=lambda m: (m["a"], m["b"], TOPICS.index(m["t"]))); ca, cb = collections.Counter(m["a"] for m in ms), collections.Counter(m["b"] for m in ms); ia, ib = collections.Counter(), {}
    for m in sorted(ms, key=lambda m: (m["b"], m["a"], TOPICS.index(m["t"]))): ib[id(m)] = ib.get(m["b"], 0); ib[m["b"]] = ib.get(m["b"], 0) + 1
    for y in range(lo, hi + 1):
        big = y % 5 == 0
        out.append(f'<path class="tick" d="M{X(y):.1f} {top - (9 if big else 5)}V{top}M{X(y):.1f} {bot}V{bot + (9 if big else 5)}"/>')
        if y % step == 0: out.append(f'<text x="{X(y):.1f}" y="{top - 16}">{y}</text><text x="{X(y):.1f}" y="{bot + 28}">{y}</text>')
    for m in ms:
        x1 = X(m["a"]) + (ia[m["a"]] - (ca[m["a"]] - 1) / 2) * gap; ia[m["a"]] += 1; x2 = X(m["b"]) + (ib[id(m)] - (cb[m["b"]] - 1) / 2) * gap; my = (top + bot) / 2
        d = f"M{x1:.1f} {top}C{x1:.1f} {my:.0f} {x2:.1f} {my:.0f} {x2:.1f} {bot}"
        out.append(f'<g class="mv t-{m["t"]} {"early" if m["b"] < m["a"] else "late"}" data-u="company/{m["co"]}.html#{m["g"]}" data-n="{h(names[m["co"]])}" data-p="{h(m["name"])}" data-y="{m["a"]} to {m["b"]}"><path class="hit" d="{d}"/><path class="ln" pathLength="1" d="{d}"/></g>')
    out.append(f'<path class="rl" d="M8 {top}H{w - 8}M8 {bot}H{w - 8}"/>')
    return f'<svg class="rail {"sm" if small else "lg"}" viewBox="0 0 {w} {ht}" role="img" aria-label="{len(ms)} moved deadlines drawn as lines from the first date to the new date. {sum(m["b"] > m["a"] for m in ms)} lean later and {sum(m["b"] < m["a"] for m in ms)} lean earlier. The table below lists them all.">{"".join(out)}</svg>'
def life(gs, names):
    """One line for each promise, from the first report that states it to its deadline."""
    yr = lambda s: int(s[:4]) if s[:4].isdigit() else None; top = max([2030] + [min(g["due"], 2050) for g in gs if g["due"]]); low = min([2015] + [g["due"] for g in gs if g["due"]]); lo, hi = low - .5, top + .5
    X = lambda y: (min(y, top) - lo) / (hi - lo) * 100; n = len(gs); st = 10 if n <= 24 else 7 if n <= 50 else 4.6; w = min(3, st - 1.8); out = []; ht = n * st + 14
    for y in range(2015, top + 1, 5): out.append(f'<line class="grid" x1="{X(y):.2f}%" x2="{X(y):.2f}%" y1="0" y2="{ht:.0f}"/>')
    for i, g in enumerate(sorted(gs, key=lambda g: (TOPICS.index(g["topic"]), g["first"][:4], g["due"] or 9999, g["name"]))):
        a, b, y = yr(g["first"]), g["due"] or yr(g["last"]), 7 + (i + .5) * st
        if not a: continue
        x1, x2 = sorted((X(a), X(b or a))); xy = f'x1="{x1:.2f}%" x2="{x2:.2f}%" y1="{y:.1f}" y2="{y:.1f}"'
        out.append(f'<g class="mv t-{g["topic"]}{"" if g["due"] else " open"}" data-u="#{g["id"]}" data-n="{h(g["name"])}" data-p="{h(g["label"][0].upper() + g["label"][1:])}{f" ({g["label_year"]} deadline)" if g["label_year"] else ""}" data-y="{f"First stated {a}, due {g['due']}" if g["due"] else f"First stated {a}, no date given"}"><line class="hit" {xy} style="stroke-width:{st:.1f}"/><line class="ln" {xy} style="stroke-width:{w:.1f}"/>{f"""<circle cx="{X(g['due']):.2f}%" cy="{y:.1f}" r="{min(4, st * .55):.1f}"/>""" if g["due"] else ""}</g>')
    lab = "".join(f'<span style="left:{X(y):.2f}%">{y}</span>' for y in range(2015, top + 1, 5))
    return f'<div class="yrs" aria-hidden="true">{lab}</div><svg class="lines" width="100%" height="{ht:.0f}" role="img" aria-label="{plural(n, "promise")} drawn as lines, from the first report that states each one to its deadline. All of them are listed below.">{"".join(out)}</svg><div class="yrs" aria-hidden="true">{lab}</div>', X
def bars(cnt, link, notes=None, split=None):
    top = max(cnt.values()); r = []
    def parts(l): return "".join(f'<i class="t-{t}" style="flex:{split[l, t]}" title="{t.capitalize()}: {split[l, t]}"></i>' for t in TOPICS if split and split[l, t])
    for l, n in cnt.items():
        name = f'<a href="{link(l)}">{h(l[0].upper() + l[1:])}</a>' if link(l) and n else h(l[0].upper() + l[1:])
        r.append(f'<tr><th scope="row">{icon(l) if l in ICON else icon("waiting for review")}<span>{name}<small>{h((notes or {}).get(l) or MEANING.get(l, ""))}</small></span></th><td class="c">{num(n)}</td><td class="p"><span class="b{" wait" if l == "held back" else ""}" style="--n:{n / top:.4f}"{" hidden" if not n else ""}>{parts(l)}</span></td></tr>')
    return f'<table class="bars"><colgroup><col class="c1"><col class="c2"><col></colgroup><thead class="vh"><tr><th>Label</th><th>Promises</th><th>Share</th></tr></thead><tbody>{"".join(r)}</tbody></table>'
def near(c, l):
    """Links to the companies before and after this one in its sector."""
    i = l.index(c); a, b = l[i - 1], l[(i + 1) % len(l)]; s = SECTORS[c["sector"]]
    return f'<nav class="near" aria-label="More companies: {h(s)}">' + "".join(f'<p><span>{w} in {h(s.lower())}</span><a href="{x["id"]}.html">{h(x["name"])}</a></p>' for w, x in (("Previous", a), ("Next", b))) + "</nav>"
TRY = ("Which water promises did Danone meet?", "Which clothing companies moved a deadline?", "What did Nestlé promise on plastic?", "Which packaging promises were due in 2025?", "Which palm oil promises were replaced?", "Did Tesco move any deadlines?")
def main():
    D = S.load(); T, goals, cos = D["totals"], D["goals"], D["companies"]; names = {c["id"]: c["name"] for c in cos}; gn = {g["id"]: (g["company"], g["name"]) for g in goals}; sect = {c["id"]: c["sector"] for c in cos}
    [shutil.rmtree(os.path.join(OUT, x), ignore_errors=True) for x in ("logo", "fonts")]; shutil.copytree(SRC, OUT, dirs_exist_ok=True); by = collections.defaultdict(list); [by[g["company"]].append(g) for g in goals]
    cnt = collections.Counter(g["label"] for g in goals)
    lp = os.path.join(ROOT, "data", "logos.csv"); logo = {r["company_id"]: [int(r[k]) for k in "xywh"] for r in csv.DictReader(open(lp, encoding="utf-8")) if r["w"]} if os.path.exists(lp) else {}
    mark = lambda i: f'<img src="../logo/{i}.webp" alt="" width="{logo[i][2]}" height="{logo[i][3]}">' if i in logo else ""
    # home
    moves = [dict(co=g["company"], g=g["id"], t=g["topic"], name=g["name"], a=c["year_from"], b=c["year_to"], c=c) for g in goals for c in g["changes"] if "deadline moved" in c["labels"]]
    later = sum("deadline later" in m["c"]["direction"] for m in moves); early = sum("deadline earlier" in m["c"]["direction"] for m in moves); assert later + early == len(moves) == T["moved_shown"]
    drawn = [m for m in moves if m["a"] and m["b"] and m["a"] != m["b"]]; rows = "".join(f'<tr><td><a href="company/{m["co"]}.html#{m["g"]}">{h(names[m["co"]])}</a></td><td>{h(m["name"])}</td><td>{h(S.one(next((d[1] for d in m["c"]["details"] if d[0] == "Deadline"), m["a"])))}</td><td>{h(S.one(next((d[2] for d in m["c"]["details"] if d[0] == "Deadline"), m["b"])))}</td></tr>' for m in sorted(moves, key=lambda m: (names[m["co"]].lower(), m["a"])))
    ex = next(c for g in goals if g["id"] == "carrefour-g77" for c in g["changes"] if c["labels"] == ["deadline moved"])
    exg = next(g for g in goals for c in g["changes"] if c is ex)
    every = {l: cnt[l] for l in S.LABELS}; every["held back"] = T["hidden"]
    notes = {"held back": "Not shown, because the two readings disagreed or a page was unclear."}
    most = max(len(v) for v in by.values())
    def mini(gs, most): k = collections.Counter(g["topic"] for g in gs); return f'<i class="mini" aria-hidden="true" style="width:{len(gs) / most * 100:.1f}%">' + "".join(f'<i class="t-{t}" style="flex:{k[t]}"></i>' for t in TOPICS if k[t]) + "</i>" if gs else ""
    listing = "".join(f'<section><h3>{SECTORS[s]}</h3><ul>{"".join(f"""<li><a href="company/{c["id"]}.html">{h(c["name"].split(" (")[0])}</a><span>{len(by[c["id"]]) or "–"}</span>{mini(by[c["id"]], most)}</li>""" for c in sorted((c for c in cos if c["sector"] == s), key=lambda c: c["name"].lower()))}</ul></section>' for s in SECTORS)
    page("Promise Ledger: what happened to companies’ promises on plastic, waste, water and nature", f'''<div class="orbit"><canvas aria-hidden="true"></canvas><div class="mid"><h1>When companies moved a deadline, {later} times out of {len(moves)} they moved it later.</h1>
<p class="what">Promise Ledger shows what large companies promised on plastic, packaging, waste, water and nature, and what they reported later.</p>
<form class="find" action="explore.html" role="search"><label for="q">Find a company</label><div class="box"><input id="q" name="q" type="search" autocomplete="off" placeholder="Try Danone or Tesco…" role="combobox" aria-expanded="false" aria-controls="hits" aria-autocomplete="list"><button>Search</button><ul id="hits" role="listbox" aria-label="Companies" hidden></ul></div></form></div>
<div class="wrap under"><span>{len(cos)} companies, one ring for each sector. <span class="xs">The bar under each one is its promises by topic. </span><span class="drag" hidden>Drag to spin.</span></span><button class="plain" id="spin" type="button" hidden>Pause</button></div><div class="tip" hidden></div></div>
<section class="wrap sec first"><h2>Where the deadlines went</h2><p class="lede">Each line runs from the first date a company gave to the new one.</p><figure class="moves"><figcaption class="under"><span>First date given</span>{KEY}</figcaption>{rail(drawn, names, 1200, 380, 2, False)}{rail(drawn, names, 360, 330, 5, True)}<p class="under"><span>New date given</span><span class="seg" role="group" aria-label="Show" hidden><button type="button" aria-pressed="true" data-v="">All {len(moves)}</button><button type="button" aria-pressed="false" data-v="late">{later} later</button><button type="button" aria-pressed="false" data-v="early">{early} earlier</button></span></p><div class="tip" hidden></div></figure>
<details class="tbl"><summary>See all {len(moves)} as a table</summary><div class="scroll" tabindex="0" role="region" aria-label="Moved deadlines"><table><thead><tr><th>Company</th><th>Promise</th><th>First date</th><th>New date</th></tr></thead><tbody>{rows}</tbody></table></div></details>
<p class="fine">These are promises on plastic, packaging, waste, water and nature. Another {T["moved_waiting"]} moved deadlines are held back and not counted, mostly because the two readings disagreed.{f" {len(moves) - len(drawn)} of the {len(moves)} moved within the same year, so they are in the table and not in the drawing." if len(moves) - len(drawn) > 1 else ""}</p></section>
<section class="grow"><div class="wrap"><p class="year" aria-hidden="true">{digits(ex["year_from"], ex["year_to"])}</p><h2>The same promise, one report later</h2><p class="lede">{h(names[exg["company"]])} kept the goal and changed the date. Company pages show every change like this, with the report page it came from.</p>{compare(ex)}<p><a class="go" href="company/{exg["company"]}.html#{exg["id"]}">See the full history of this promise</a></p></div></section>
<section class="wrap sec"><h2>What happened to every promise</h2><p class="lede">We found {num(T["goals"])} promises by {sum(bool(c["goals"]) for c in cos)} companies in {num(T["documents"])} reports. Each one is counted once below.<span id="howto" hidden> Every dot is a promise. Point at one to see what it says, or group them another way.</span></p><div class="under dotbar" hidden><div class="seg" role="group" aria-label="Group the promises by"><button type="button" aria-pressed="true" data-v="label">What happened</button><button type="button" aria-pressed="false" data-v="due">Latest deadline</button><button type="button" aria-pressed="false" data-v="sector">Sector</button><button type="button" aria-pressed="false" data-v="topic">Main topic</button></div>{KEY}</div><div class="plot">{bars(every, lambda l: f"explore.html?label={l.replace(' ', '+')}" if l in S.LABELS else "", notes, collections.Counter((g["label"], g["topic"]) for g in goals))}<div class="tip" hidden></div></div><p class="fine">This is not a success rate. AI chose these labels from the companies’ own reports, and no person checked them one by one. <a href="method.html#accuracy">What we checked</a></p></section>
<section class="wrap newbar"><!--news--><!--/news--></section>
<section class="wrap sec"><h2>Look up a company</h2><p class="lede">These are the 20 largest companies by revenue in each of five sectors, picked by a written rule before we read their reports. The number is how many of a company’s promises you can read here. A dash means we found none to show or could not open the reports.</p><div class="cos">{listing}</div></section>''', "index.html", desc=f"{num(T['shown'])} promises on plastic, packaging, waste, water and nature from {sum(bool(by[c['id']]) for c in cos)} large companies, each linked to the page it came from.")
    # companies
    kin = {s: sorted((c for c in cos if c["sector"] == s), key=lambda c: c["name"].lower()) for s in SECTORS}
    order = {l: i for i, l in enumerate(("replaced", "deadline moved", "revised", "met", "partly met", "missed", "no longer mentioned", "in progress", "unclear", "waiting for review"))}
    for c in cos:
        gs = by[c["id"]]; k = collections.Counter(g["label"] for g in gs); have = {d["covers"][:4] for d in c["docs"]}; read = [y for y in map(str, range(2015, 2027))]
        pic, X = life(gs, names) if gs else ("", None)
        strip = "".join(f'<li class="{"on" if y in have else ""}"{f""" style="left:{X(int(y)):.2f}%" """ if X else ""}><i></i><b class="vh">{y}: {"read" if y in have else "no report read"}</b></li>' for y in read)
        chart = f'<figure class="life moves"><figcaption class="under"><span>Each line is one promise. It runs from the first report that states it to its deadline. Dotted lines have no date.</span>{KEY}</figcaption>{pic}<ol class="strip" aria-label="Report years we read">{strip}</ol><p class="note"><span class="on"><i></i>We read a report for that year</span><span><i></i>We did not</span></p><div class="tip" hidden></div></figure>' if gs else ""
        gone = c["goals"] - len(gs)
        lead = f'{plural(len(gs), "promise")} from {plural(len(c["docs"]), "report")}.' if gs else ("We could not open any of this company’s reports, so nothing is recorded." if not c["docs"] else f'We read {plural(len(c["docs"]), "report")} and found no promise to show.' if not c["goals"] else "Every promise we found is held back, because the two readings disagreed or a page was unclear.")
        extra = f' Another {plural(gone, "promise")} {"is" if gone == 1 else "are"} held back, because the two readings disagreed or a page was unclear.' if gone and gs else ""
        gap = f'<p class="gap">Missing reports: {h(c["gap"])}.</p>' if c["gap"] else ""
        if c["id"] == "chanel": lead = "We read two reports. Every dated goal in them is about carbon or renewable electricity, which this site leaves out."
        if c["id"] == "shein" and not c["docs"]: lead = "We have not read any of this company’s reports, so nothing is recorded."
        filt = f'<div class="filt" hidden><div role="group" aria-label="Topic"><button aria-pressed="true" data-k="t" data-v="">All topics</button>{"".join(f"""<button aria-pressed="false" data-k="t" data-v="{t}">{sw(t)}{t.capitalize()} <span>{sum(t in g["topics"] for g in gs)}</span></button>""" for t in TOPICS if any(t in g["topics"] for g in gs))}</div><div role="group" aria-label="Label"><button aria-pressed="true" data-k="l" data-v="">All labels</button>{"".join(f"""<button aria-pressed="false" data-k="l" data-v="{l}">{icon(l)}{l.capitalize()} <span>{k[l]}</span></button>""" for l in order if k[l])}</div><p class="vh" aria-live="polite"></p></div>' if len(gs) > 3 else ""
        body = "".join(f'<section class="tp t-{t}"><h2>{t.capitalize()}</h2>{"".join(goal(g, gn) for g in sorted((g for g in gs if g["topic"] == t), key=lambda g: (order[g["label"]], g["due"] or 9999, g["name"])))}</section>' for t in TOPICS if any(g["topic"] == t for g in gs))
        how = {"paid": "One AI model read these reports and a second pass coded each statement again.", "plan": "Claude, running on a subscription plan, read these reports and a second reader coded each statement again.", "": ""}[c["read"]]
        deals = "".join(f'''<li><span class="yr">{YEAR.get(e["year"], e["year"])}</span><div><h3>{own(e["event"])}</h3><p>“{h(e["quote"])}” {src(e["source"])}</p>{f"""<p>{own(e["affects"])}{f" “{h(e['aquote'])}” {src(e['asource'])}" if e["aquote"] else ""}</p>""" if e["affects"] else ""}</div></li>''' for e in c["events"])
        deals = f'<section class="deals"><h2>Mergers, purchases and sales</h2><p class="lede">These can change what a promise covers. We list them for context, and they do not show why a promise changed.</p><ol class="line">{deals}</ol></section>' if deals else ""
        docs = "".join(f'<li><a class="src" href="{h(d["url"])}" rel="noopener">{h(d["title"])}{"" if d["covers"] in d["title"] else ", " + h(d["covers"])}</a> <span>{d["pages"] + " pages, " if d["pages"] else ""}{"downloaded " + d["retrieved"] if d["retrieved"] else ""}</span></li>' for d in c["docs"])
        web = "".join(f'<li><a class="src" href="{h(p["url"])}" rel="noopener">{h(re.sub("^https?://(www.)?", "", p["url"])[:70])}</a> <span>{"opened" if p["result"] == "loaded" else "would not open"} {p["checked"]}</span></li>' for p in c["pages"])
        page(f'{c["name"]}: promises on plastic, waste, water and nature | Promise Ledger', f'''<div class="hero co"><div class="wrap"><p class="crumb"><a href="../index.html">All companies</a> <span aria-hidden="true">/</span> {SECTORS[c["sector"]]}</p><div class="who"><h1>{h(c["name"])}</h1>{mark(c["id"])}</div><p class="lede">{lead}{extra}</p><!--newrep--><!--/newrep-->{chart}</div></div>
<div class="wrap sec">{filt}{body}{deals}{f'<section class="docs" id="checked"><h2>What we checked</h2>{f"<p>{how} That gave {plural(c['statements'], 'statement')}.</p>" if how else ""}{gap}{f"<ul>{docs}</ul>" if docs else ""}{f"<h3>Goals pages</h3><ul>{web}</ul>" if web else ""}</section>'}{near(c, kin[c["sector"]])}</div>''', f'company/{c["id"]}.html', desc=f'What {c["name"]} promised on plastic, packaging, waste, water and nature, how the wording changed, and what it reported.')
    # 2025
    due = [{**g, "label": S.label_in(g, 2025)} for g in goals if 2025 in g["dues"]]; k = collections.Counter(g["label"] for g in due); rowz = ""
    for s in SECTORS:
        cs = [(c, sorted((g for g in due if g["company"] == c["id"]), key=lambda g: (order[g["label"]], TOPICS.index(g["topic"])))) for c in cos if c["sector"] == s]; cs = [x for x in cs if x[1]]
        rowz += f'<tbody><tr class="sh"><th colspan="2" scope="colgroup">{SECTORS[s]}</th></tr>' + "".join(f'<tr><th scope="row"><a href="company/{c["id"]}.html">{h(c["name"].split(" (")[0])}</a></th><td><ul class="dots">{"".join(f"""<li><a class="t-{g["topic"]}" href="company/{c["id"]}.html#{g["id"]}" title="{h(g["name"])}: {g["label"]}">{icon(g["label"])}<span class="vh">{h(g["name"])}: {g["label"]}</span></a></li>""" for g in gs)}</ul></td></tr>' for c, gs in sorted(cs, key=lambda x: -len(x[1]))) + "</tbody>"
    page("Promises due in 2025 | Promise Ledger", f'''<div class="hero co"><div class="wrap"><h1>{num(len(due))} promises named 2025 as their deadline.</h1><p class="lede">They come from {len({g["company"] for g in due})} companies. When we read the reports, some covering the end of 2025 were not out yet or could not be opened.</p></div></div>
<section class="wrap sec"><div class="under"><h2>Where they stand</h2>{KEY}</div>{bars({l: k[l] for l in S.LABELS}, lambda l: f"explore.html?due=2025&amp;label={l.replace(' ', '+')}", {**notes, "in progress": "The last report we could read came out before the deadline."}, collections.Counter((g["label"], g["topic"]) for g in due))}<p class="fine">A promise counts here if 2025 was ever its deadline, even if it was later replaced or given a new date. AI chose these labels from the companies’ own reports, and no person checked them one by one. <a href="method.html#accuracy">What we checked</a></p></section>
<section class="wrap sec"><h2>Company by company</h2><p class="lede">Each symbol is one promise, colored by topic. Choose one to read its history.</p><div class="under keys"><ul class="legend">{"".join(f"<li>{tag(l)}</li>" for l in S.LABELS if k[l])}</ul>{KEY}</div><table class="board"><thead class="vh"><tr><th>Company</th><th>Promises due in 2025</th></tr></thead>{rowz}</table></section>''', "2025.html", "2025.html", desc=f"{num(len(due))} company promises on plastic, packaging, waste, water and nature that named 2025 as their deadline, and what was reported.")
    # updates: the marked places are filled by site_updates.py, here and once a week on GitHub
    late = sorted(((c, g) for g in goals for c in g["changes"] if c["to"]["covers"][:4] >= "2025" and set(c["labels"]) - {"followed by"}), key=lambda x: (-int(x[0]["to"]["covers"][:4]), names[x[1]["company"]].lower(), x[1]["name"]))
    bare = lambda s: re.sub(r"\b(by|in|the|end|of)\b|[^a-z0-9%]", "", s.lower())      # "by 2025" and "2025" are the same date
    line = lambda c, g: f'''<tr><td>{"".join(tag(l) for l in c["labels"] if l != "followed by")}</td><td><a href="company/{g["company"]}.html#{g["id"]}">{h(g["name"])}</a><small>{h(names[g["company"]])}</small></td><td>{"".join(f"<p>{h(p)} <span class='to'>to</span> {h(q)}</p>" for n, p, q in c["details"] if bare(p) != bare(q)) or "<p>The wording changed.</p>"}</td><td>{src(c["to"])}</td></tr>'''
    tab = lambda xs: f'<table class="upd"><thead><tr><th>Change</th><th>Promise</th><th>Before and after</th><th>Report</th></tr></thead><tbody>{"".join(line(*x) for x in xs)}</tbody></table>'
    page("Updates | Promise Ledger", f'''<div class="hero co"><div class="wrap"><h1>What’s new</h1><p class="lede">Once a week, software looks for new reports on the companies’ own pages and adds them here. A new report changes no promise or label until it has been read.</p><!--ran--><!--/ran--></div></div>
<section class="wrap sec"><h2>New reports</h2><!--new--><!--/new--></section>
<section class="wrap sec"><h2>Changes in the newest reports we’ve read</h2><p class="lede">We found {num(len(late))} changes in reports covering 2025 or 2026, at {len({g["company"] for _, g in late})} companies. This list grows only when new reports are read.</p>{tab(late[:12])}<details class="tbl"><summary>See the other {len(late) - 12}</summary>{tab(late[12:])}</details></section>''', "updates.html", "updates.html", desc="New company reports found by a weekly check, and the promises that changed in the newest reports we have read.")
    cov = {r["company"]: r for r in S.C.rows("coverage.csv")}; have = collections.defaultdict(list)
    for r in S.C.rows("documents.csv") + S.C.rows("report_links.csv"): have[r["company_id"]].append(r)
    newest = lambda rs: max([int(r["year_covered"][:4]) for r in rs if r["year_covered"][:4].isdigit()], default=0)
    perm = {r["company_id"]: r for r in S.C.rows("site_permissions.csv")}      # companies whose permission the project lead has recorded
    watch = dict(companies=[dict(id=c["id"], name=c["name"], page=perm.get(c["id"], {}).get("new_report_page") or cov[c["name"]]["reports_page_url"], allowed=c["id"] in perm, refused=c["id"] not in perm and bool(re.search("rules do not allow|refused our software", cov[c["name"]]["reason"])), newest=newest(have[c["id"]]), known=sorted({W.key(r["url"]) for r in have[c["id"]]}), read=sorted({W.key(r["url"]) for r in have[c["id"]] if r.get("result") == "ok"}), hosts=sorted({urllib.parse.urlsplit(r["url"]).netloc.lower() for r in have[c["id"]]})) for c in cos])
    W.save("watch.json", watch)
    # explore, ask
    small = [dict(i=g["id"], c=g["company"], n=g["name"], t=g["topics"], l=g["label"], d=g["due"], ds=g["dues"], h=sorted({l for c in g["changes"] for l in c["labels"] if l in ICON} - {g["label"]}), f=g["first"][:4], y=g["last"][:4], q=g["statements"][-1]["quote"], u=g["statements"][-1]["source"]["url"], p=g["statements"][-1]["source"]["page"], s=g["statements"][-1]["source"]["title"], **({"k": 1} if g["tracing"] else {}), **({"ly": g["label_year"]} if g["label_year"] else {}), **({"l25": x} if (x := S.label_in(g, 2025)) != g["label"] and 2025 in g["dues"] else {})) for g in sorted(goals, key=lambda g: (g["company"], order[g["label"]], g["due"] or 9999, g["name"]))]
    os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
    json.dump(dict(companies=[[c["id"], c["name"], c["sector"], len(by[c["id"]]), bool(c["docs"])] for c in cos], goals=small), open(os.path.join(OUT, "data", "goals.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump([[c["id"], c["name"], len(by[c["id"]])] for c in cos], open(os.path.join(OUT, "data", "companies.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    ci = {c["id"]: i for i, c in enumerate(cos)}
    json.dump(dict(sectors=SECTORS, c=[[c["id"], c["name"].split(" (")[0], c["sector"], [sum(g["topic"] == t for g in by[c["id"]]) for t in TOPICS], logo.get(c["id"], 0)] for c in cos]), open(os.path.join(OUT, "data", "orbit.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(dict(c=[[c["id"], c["name"], c["sector"]] for c in cos], g=[[ci[g["company"]], g["id"], g["name"], TOPICS.index(g["topic"]), S.LABELS.index(g["label"]), g["due"] or 0] for g in goals], held=T["hidden"], labels=list(S.LABELS), topics=TOPICS, sectors=SECTORS), open(os.path.join(OUT, "data", "dots.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    def table(name, head, rs):
        with open(os.path.join(OUT, "data", name), "w", newline="", encoding="utf-8-sig") as f: w = csv.writer(f); w.writerow(head); w.writerows(rs)
    table("promises.csv", "promise_id company sector promise topics label label_year deadline_year first_seen_in last_seen_in statements_not_shown tracing_goal whose_standard whose_standard_quote whose_standard_link".split(), [[g["id"], names[g["company"]], sect[g["company"]], g["name"], "; ".join(g["topics"]), g["label"], g["label_year"] or "same", g["due"] or "not found", g["first"], g["last"], g["hidden"], "yes" if g["tracing"] else "no", *((x["whose"], x["quote"], x["source"]["url"] if x["source"] else "") if (x := g["standard"]) else ("not checked", "", ""))] for g in goals])
    table("company_events.csv", "company year kind event quote link effect_on_figures_or_goals effect_quote effect_link".split(), [[c["name"], e["year"], e["kind"], e["event"], e["quote"], e["source"]["url"], e["affects"], e["aquote"], e["asource"]["url"] if e["asource"] else ""] for c in cos for e in c["events"]])
    table("statements.csv", "statement_id promise_id company year_covered quote target deadline baseline scope measure result result_basis result_quote result_page document page link".split(), [[s["id"], g["id"], names[g["company"]], x["covers"], s["quote"], s["target"], s["deadline"], s["baseline"], s["scope"], s["measure"], s["result"] or "none stated", s.get("how", ""), s.get("rquote", ""), s["rsource"]["page"] if s["result"] else "", x["title"], x["page"], x["url"]] for g in goals for s in g["statements"] for x in [s["source"]] + s["same"]])
    table("changes.csv", "promise_id company labels direction before before_link after after_link company_says explanation explanation_link".split(), [[g["id"], names[g["company"]], "; ".join(c["labels"]), "; ".join(c["direction"]), c["before"], c["frm"]["url"], c["after"], c["to"]["url"], c["says"], c["explanation"]["quote"] if c["explanation"] else "", c["explanation"]["source"]["url"] if c["explanation"] else ""] for g in goals for c in g["changes"]])
    shutil.copy(os.path.join(ROOT, "docs", "data_dictionary.md"), os.path.join(OUT, "data", "data_dictionary.md"))
    opt = lambda xs: "".join(f'<option value="{h(v)}">{h(t)}</option>' for v, t in xs)
    page("Explore every promise | Promise Ledger", f'''<div class="hero co"><div class="wrap"><h1>Explore every promise</h1><form id="ex" class="ctl"><div class="wide"><label for="q">Company or words</label><input id="q" name="q" type="search" autocomplete="off" placeholder="Palm oil, Nestlé, recycled…"></div>
<div><label for="topic">Topic</label><select id="topic" name="topic"><option value="">All</option>{opt((t, t.capitalize()) for t in TOPICS)}</select></div><div><label for="sector">Sector</label><select id="sector" name="sector"><option value="">All</option>{opt(SECTORS.items())}</select></div><div><label for="due">Deadline</label><select id="due" name="due"><option value="">Any year</option>{opt((y, y) for y in sorted({y for g in goals for y in g["dues"]}))}<option value="none">No date</option></select></div><div><label for="label">Label</label><select id="label" name="label"><option value="">All</option>{opt((l, l.capitalize()) for l in S.LABELS)}</select></div></form></div></div>
<div class="wrap sec"><div class="count"><p id="n" aria-live="polite">Loading…</p><p class="tools"><button id="clear" type="button" hidden>Clear filters</button><label for="sort">Sort by<select id="sort" name="sort" form="ex"><option value="">Company</option><option value="soon">Earliest deadline</option><option value="late">Latest deadline</option></select></label><button id="dl" class="plain" type="button">Download these results</button></p></div><table class="res-t"><thead><tr><th>Label</th><th>Promise</th><th>Topic</th><th>Due</th><th>Latest wording</th></tr></thead><tbody id="rows"></tbody></table><button id="more" type="button" hidden>Show 50 more</button><noscript><p>This table needs JavaScript. The files below hold the same data.</p></noscript>
<section class="docs"><h2>Download everything</h2><ul><li><a href="data/data_dictionary.md" download>Data dictionary</a> <span>what every column and value means</span></li><li><a href="data/promises.csv" download>Promises</a> <span>{num(len(goals))} rows, one per promise</span></li><li><a href="data/statements.csv" download>Statements</a> <span>every quote, with its page and link</span></li><li><a href="data/changes.csv" download>Changes</a> <span>{num(sum(len(g["changes"]) for g in goals))} rows, before and after</span></li><li><a href="data/company_events.csv" download>Mergers, purchases and sales</a> <span>{num(sum(len(c["events"]) for c in cos))} rows, each with its page and link</span></li></ul><p>You may reuse the data if you credit “Promise Ledger by Daniel Kim”. It is licensed under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. <a href="method.html#reuse">What the license covers</a></p></section></div>''', "explore.html", "explore.html", desc="Filter promises by topic, sector, deadline and label, and download the data.")
    page("Page not found | Promise Ledger", '''<div class="hero co"><div class="wrap"><h1>Page not found</h1><p class="lede">This address does not match any page here. You can <a href="index.html">look up a company</a> or <a href="explore.html">search every promise</a>.</p></div></div>''', "404.html", desc="This address does not match any page on Promise Ledger.")
    page("Ask the ledger | Promise Ledger", f'''<div class="hero co"><div class="wrap"><h1>Ask the ledger</h1><p class="lede">Ask about a company, a topic, a year or a label. You get a list of matching promises, each with its report page. The search matches your words against the dataset and uses no AI.</p><form id="ask" class="find"><label for="aq">Your question</label><div class="box"><input id="aq" name="q" type="search" autocomplete="off" placeholder="Did Tesco move any deadlines?"><button>Ask</button></div></form></div></div><div class="wrap sec" id="ans" aria-live="polite"></div><noscript><p class="wrap">This page needs JavaScript.</p></noscript><section class="wrap try"><h2>Questions to try</h2><ul>{"".join(f'<li><a href="?q={urllib.parse.quote_plus(x)}">{h(x)}</a></li>' for x in TRY)}</ul></section>''', "ask.html", "ask.html", desc="Search the dataset with a plain question. Answers come only from the dataset, with sources.")
    lab = "".join(f"<div><dt>{tag(l)}</dt><dd>{h(MEANING[l])}</dd></div>" for l in S.LABELS)
    miss = [c for c in cos if not c["docs"]]
    body = open(os.path.join(SRC, "method.html"), encoding="utf-8").read(); os.remove(os.path.join(OUT, "method.html"))
    ws = collections.Counter(g["standard"]["whose"] for g in goals if g["standard"])
    fill = dict(notshown=num(T["review"] + T["held"]), corrections=corrections(json.load(open(os.path.join(ROOT, "site", "settings.json"), encoding="utf-8"))["github_repo"]), labels=lab, missing=", ".join(h(c["name"].split(" (")[0]) for c in miss), nmissing=len(miss), ncompanies=sum(bool(c["goals"]) for c in cos), nnames=len(cos) - len(logo), nevents=sum(len(c["events"]) for c in cos), nstandard=sum(ws.values()), ncompany=ws["company"], noutside=ws["outside"], nboth=ws["both"], nnone=ws["not found"], **{a: num(b) for a, b in T.items()})
    toc = '<nav class="toc" aria-label="On this page"><ul>' + "".join(f'<li><a href="#{a}">{b}</a></li>' for a, b in re.findall(r'<h2 id="(\w+)">(.*?)</h2>', body)) + "</ul></nav>"
    body = body.replace('<div class="wrap sec prose">', '<div class="wrap sec prose">' + toc, 1)
    page("Method | Promise Ledger", re.sub(r"\{\{(\w+)\}\}", lambda m: str(fill[m[1]]), body), "method.html", "method.html", desc="How the promises were found, what the labels mean, what was checked and what was not.")
    for folder, edits in ((PLAIN, []), (OUT, EDITS))[KEEP:]: W.render(folder, watch, W.load("updates.csv", []), W.load("updates_status.json", None), edits, USED)
    lost = [e for i, e in enumerate(EDITS) if i not in USED]
    if lost: print(len(lost), "text edits no longer match any page, because the original wording changed:", *("  " + re.sub("<[^>]+>", "", e["was"])[:90] for e in lost), sep="\n")
    print("built", sum(len(f) for _, _, f in os.walk(OUT)), "files;", len(goals), "promises;", len(due), "due in 2025;", later, "later", early, "earlier", len(moves) - len(drawn), "not drawn")
if __name__ == "__main__": main()
