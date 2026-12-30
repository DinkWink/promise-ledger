"""Turn a saved HTML page into plain text for reading. Usage: python html2text.py file.html"""
import sys, re, html
t = open(sys.argv[1], encoding="utf-8", errors="replace").read()
t = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>", " ", t)
t = re.sub(r"(?i)<(br|/p|/div|/li|/tr|/h[1-6]|/section|/td|/th)[^>]*>", "\n", t)
t = html.unescape(re.sub(r"<[^>]+>", " ", t))
t = re.sub(r"[ \t]+", " ", t)
print(re.sub(r"\s*\n\s*", "\n", t).strip())
