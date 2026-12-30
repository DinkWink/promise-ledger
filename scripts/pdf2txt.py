"""Print a PDF's text page by page. Usage: python pdf2txt.py file.pdf [first] [last]"""
import sys, pypdfium2 as p
d = p.PdfDocument(sys.argv[1]); a = int(sys.argv[2]) if len(sys.argv) > 2 else 1
b = int(sys.argv[3]) if len(sys.argv) > 3 else len(d)
print("PAGES", len(d))
for i in range(a - 1, min(b, len(d))):
    print(f"\n--- page {i+1} ---\n" + d[i].get_textpage().get_text_range())
