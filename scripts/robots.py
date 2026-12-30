"""Decide whether a site's robots.txt lets our script fetch a URL.
Follows RFC 9309: the longest matching rule wins, "allow" wins a tie, and
"*" and "$" work as wildcards. (Python's built-in parser ignores wildcards,
so it would miss rules such as "Disallow: /*.pdf$".)
Usage: python scripts/robots.py URL [URL ...]   |   python scripts/robots.py --test"""
import re, sys, urllib.parse, functools, requests
UA = "PromiseLedgerResearch/0.1 (non-commercial student research)"
TOKEN = "promiseledgerresearch"

def rules_for(text, token=TOKEN):
    groups, agents, rules, in_rules = [], [], [], False
    for line in text.splitlines():
        line = line.split("#")[0].strip().lstrip("\ufeff")
        if ":" not in line: continue
        k, v = (x.strip() for x in line.split(":", 1)); k = k.lower()
        if k == "user-agent":
            if in_rules: groups.append((agents, rules)); agents, rules, in_rules = [], [], False
            agents.append(v.split("/")[0].lower())
        elif k in ("allow", "disallow"):
            in_rules = True
            if v: rules.append((k == "allow", v))
        elif k == "crawl-delay":
            in_rules = True
            try: rules.append(("delay", float(v)))
            except ValueError: pass
    groups.append((agents, rules))
    mine = [r for a, rs in groups if token in a for r in rs]
    named = any(token in a for a, _ in groups)
    return mine if named else [r for a, rs in groups if "*" in a for r in rs]

def matches(pattern, path):
    end = pattern.endswith("$"); p = pattern[:-1] if end else pattern
    return re.match("".join(".*" if c == "*" else re.escape(c) for c in p) + ("$" if end else ""), path) is not None

def decide(text, url):
    u = urllib.parse.urlsplit(url); path = (u.path or "/") + ("?" + u.query if u.query else "")
    rules = rules_for(text); best = (-1, True)
    for allow, pat in rules:
        if allow == "delay": continue
        if matches(pat, path) and (len(pat), allow) > best: best = (len(pat), allow)
    delay = max([v for a, v in rules if a == "delay"], default=0)
    return best[1], delay

@functools.lru_cache(maxsize=None)
def _fetch(origin):
    r = requests.get(origin + "/robots.txt", headers={"User-Agent": UA}, timeout=10)
    return r.status_code, r.text, r.headers.get("content-type", "")

def check(url):
    """Returns (allowed, wait_seconds, reason)."""
    u = urllib.parse.urlsplit(url)
    status, text, ctype = _fetch(f"{u.scheme}://{u.netloc}")
    if status in (401, 403, 429) or status >= 500: return False, 0, f"robots.txt answered {status}, treated as no"
    if status >= 400 or "<html" in text[:500].lower(): return True, 0, "no robots.txt"
    ok, delay = decide(text, url)
    return ok, delay, "allowed" if ok else "disallowed by robots.txt"

def test():
    t = "User-agent: *\nDisallow: /*.pdf$\nDisallow: /private/\nAllow: /private/open/\nCrawl-delay: 5\n"
    d = lambda path, text=t: decide(text, "https://x.com" + path)
    assert d("/a/report.pdf") == (False, 5) and d("/a/report.pdf?v=2")[0] and d("/a.html")[0]
    assert not d("/private/a")[0] and d("/private/open/a")[0]
    assert d("/x", "User-agent: Googlebot\nDisallow: /\n")[0]
    assert not d("/x", "User-agent: a\nUser-agent: *\nDisallow: /\n")[0]
    two = "User-agent: *\nDisallow: /\n\nUser-agent: PromiseLedgerResearch\nDisallow: /no\n"
    assert d("/yes", two)[0] and not d("/no", two)[0]
    assert d("/p", "User-agent: *\nDisallow:\n")[0] and d("/p", "User-agent: *\nDisallow: /p\nAllow: /p\n")[0]
    print("robots tests passed")

if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]: test()
    else:
        for u in sys.argv[1:]: print(*check(u), u)
