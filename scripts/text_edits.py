"""Put the project lead's own wording on the website. The edits are in site/text_edits.json, written by scripts/edit_text.py and used every time a page is built.
Each edit holds the wording a page had ("was") and the new wording ("now"). {0}, {1} stand for numbers that come from the data, so an edited sentence keeps its numbers up to date
and one edit covers every page that uses the same sentence. An empty "now" takes the paragraph out."""
import json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FILE = os.path.join(ROOT, "site", "text_edits.json")
CUT = re.compile(r"(<[^>]+>|&[#\w]+;)"); NUM = re.compile(r"\d+(?:,\d{3})*")
def load(): return json.load(open(FILE, encoding="utf-8")) if os.path.exists(FILE) else []
def save(edits):
    with open(FILE + ".new", "w", encoding="utf-8") as f: json.dump(edits, f, indent=1, ensure_ascii=False); f.write("\n")
    os.replace(FILE + ".new", FILE)
def level(inner): return re.sub(r'\b(href|src)="\.\./', r'\1="', inner)      # company pages sit one folder down
def slots(inner):
    """The text with its numbers taken out: ("{0} promises from {1} reports.", ["22", "4"])."""
    got = []; put = lambda m: (got.append(m[0]), "{%d}" % (len(got) - 1))[1]
    return "".join(x if CUT.fullmatch(x) else NUM.sub(put, x) for x in CUT.split(level(inner))), got
def reuse(new, numbers):
    """The new wording with every number that was in the old one turned back into its place holder. Returns (wording, numbers typed by hand)."""
    left, typed = list(enumerate(numbers)), []
    def put(m):
        for k, (i, n) in enumerate(left):
            if n == m[0]: del left[k]; return "{%d}" % i
        typed.append(m[0]); return m[0]
    return "".join(x if CUT.fullmatch(x) else NUM.sub(put, x) for x in CUT.split(level(new))), typed
def finish(now, numbers, up): return re.sub(r'\b(href|src)="(?!https?:|#|\.\./|/)', rf'\1="{up}', re.sub(r"\{(\d+)\}", lambda m: numbers[int(m[1])], now))
def pattern(e):
    rx = "".join(r"(\d+(?:,\d{3})*)" if re.fullmatch(r"\{\d+\}", x) else re.sub(r'(href|src)="', r'\1="(?:\.\./)?', re.escape(x).replace('\\"', '"').replace("\\=", "=")) for x in re.split(r"(\{\d+\})", e["was"]))
    return re.compile(rf'(<(?P<tag>h1|h2|h3|p|summary|dd|label|caption|figcaption|li|span|small)(?: [^>]*)?>){rx}(?P<end></(?P=tag)>)')
def hint(e): return max(re.split(r"\{\d+\}|<[^>]+>", e["was"]), key=len)      # the longest plain piece, to skip most pages quickly
def apply(text, edits, up, used=None):
    for i, e in enumerate(edits):
        if hint(e) not in text: continue
        def put(m):
            if used is not None: used.add(i)
            return m[1] + finish(e["now"], m.groups()[2:-1], up) + m["end"] if e["now"] else ""
        text = pattern(e).sub(put, text)
    return text
