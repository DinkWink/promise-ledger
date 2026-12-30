"""One shared way to read a PDF page and to compare a quote with it."""
import re, threading, unicodedata, pypdfium2
PDF_LOCK = threading.RLock()      # the PDF library crashes if two threads use it at once
def norm(s):
    s = unicodedata.normalize("NFKC", s).replace("\ufffe", "").replace("\u00ad", "").replace("\uffff", "")
    s = s.translate(str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "‑": "-", "\u2010": "-"}))
    return re.sub(r"\s+", " ", s).strip().lower()
def backwards(line):
    """True if a line of (character, x position) pairs has its words stored right to left."""
    starts = [x for k, (c, x) in enumerate(line) if not c.isspace() and (k == 0 or line[k-1][0].isspace())]
    back = sum(b < a for a, b in zip(starts, starts[1:])); return back > len(starts) - 1 - back
def in_reading_order(line, back=None):
    """The same characters, sorted by where they sit on the page. In these files every closing bracket is stored as an opening one, so that is put right too."""
    if not (backwards(line) if back is None else back): return "".join(c for c, x in line)
    return re.sub(r"(?<=\S)\((?=[\s.,;:)]|$)", ")", "".join(c for c, x in sorted(line, key=lambda p: p[1])))
def placed_lines(tp, sample=0):
    """A page's text as lines of (character, x position). Call it with PDF_LOCK held. With `sample`, only that many of the longest lines."""
    import ctypes
    text = tp.get_text_range(); x, y = ctypes.c_double(), ctypes.c_double(); spans, at = [], 0
    if len(text) != tp.count_chars(): return None      # positions would not line up with the text
    for part in text.split("\n"): spans.append((at, at + len(part))); at += len(part) + 1
    if sample: spans = sorted(spans, key=lambda s: s[0] - s[1])[:sample]
    def place(k): pypdfium2.raw.FPDFText_GetCharOrigin(tp, k, x, y); return text[k], x.value
    return [[place(k) for k in range(a, b) if text[k] != "\r"] for a, b in spans]
def natural_text(tp):
    """Page text in reading order. Some PDFs (Kao 2018-2021, Shiseido 2022-2023) store each line's words right to left."""
    first = placed_lines(tp, sample=8)
    if first is None or sum(map(backwards, first)) < 2: return tp.get_text_range()      # nearly every page stops here
    lines = placed_lines(tp)
    many = [l for l in lines if sum(c.isspace() for c, x in l) >= 3]
    if len(many) < 5 or 2 * sum(map(backwards, many)) <= len(many): return tp.get_text_range()
    return "\r\n".join(map(in_reading_order, lines))
def readable_quote(tp, quote):
    """A quote copied from a page stored right to left, put into reading order. None if it is not on the page or nothing needs changing."""
    lines = placed_lines(tp); flat = [(c, x, n) for n, l in enumerate(lines or []) for c, x in l + [("\n", 0)]]
    squash = lambda q: re.sub(r"\s+", "", q); solid = [k for k, (c, x, n) in enumerate(flat) if not c.isspace()]
    at = "".join(flat[k][0] for k in solid).find(squash(quote))
    if at < 0 or not squash(quote): return None
    part = flat[solid[at]:solid[at + len(squash(quote)) - 1] + 1]; back = {n: backwards(lines[n]) for c, x, n in part}
    if not any(back.values()): return None
    out = [in_reading_order([(c, x) for c, x, m in part if m == n and c != "\n"], back[n]).strip() for n in sorted(back)]
    return re.sub(r"\s+", " ", " ".join(out)).strip()
def page_text(pdf, page):
    with PDF_LOCK: return natural_text(pdf[page - 1].get_textpage())
def pdf_pages(path):
    """All page texts of a PDF, as a list."""
    with PDF_LOCK:
        d = pypdfium2.PdfDocument(path)
        try: return [natural_text(d[i].get_textpage()) for i in range(len(d))]
        finally: d.close()
def page_picture(path, page, long_edge=1568):
    """One page as a JPEG, small enough to send to Claude."""
    import io
    with PDF_LOCK:
        d = pypdfium2.PdfDocument(path)
        try: p = d[page - 1]; img = p.render(scale=long_edge / max(p.get_size())).to_pil().convert("RGB")
        finally: d.close()
    b = io.BytesIO(); img.save(b, "JPEG", quality=80); return b.getvalue()
def pdf_length(path):
    with PDF_LOCK:
        d = pypdfium2.PdfDocument(path)
        try: return len(d)
        finally: d.close()
def quote_problem(quote, page_txt):
    """Returns '' if the quote is usable, otherwise the reason it is rejected."""
    n = len(quote.split())
    if n < 2: return "quote too short"
    if n >= 25: return f"quote has {n} words, limit is 24"
    return "" if norm(quote) in norm(page_txt) else "quote not on the cited page"
