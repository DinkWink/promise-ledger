"""Turn the logo previews in work/logos/thumb into one small picture in a single colour, site/src/logos.webp, save each one on its own in site/src/logo, and list them in data/logos.csv.
Usage: .venv/bin/python scripts/build_logos.py
The files come from Wikimedia Commons, as listed in work/logos/found.csv. Companies in NAME_ONLY show their name instead."""
import csv, os
from PIL import Image, ImageChops
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RAW = os.path.join(ROOT, "work/logos/thumb")
INK, CW, CH, COLS = (19, 33, 44), 300, 108, 10
NAME_ONLY = {"cmpc": "the file asks for credit and sharing alike", "storaenso": "the file asks for credit and sharing alike", "toyoseikan": "the file asks for credit and sharing alike",
    "kroger": "old logo", "smurfitwestrock": "logo of Smurfit Kappa, before the merger", "mbrf": "logo of Marfrig, before the merger", "reckitt": "old logo", "woolworths": "old logo",
    "alibaba": "the file is only in Chinese characters", "schwarz": "mostly the logos of its subsidiaries", "x5": "old name", "oji": "logo of Oji Paper, one company in the group", "gap": "logo of the Gap brand, not Gap Inc.", "dior": "logo of the Dior brand, not the holding company"}
def mono(p):
    """White paper becomes see-through and everything else becomes ink."""
    im = Image.open(p).convert("RGBA"); im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im).convert("RGB")
    r, g, b = im.split(); a = ImageChops.invert(ImageChops.darker(ImageChops.darker(r, g), b)); box = a.point(lambda v: 255 if v > 24 else 0).getbbox()
    if not box: return None
    a = a.crop(box); h = a.histogram(); n, top = 0, 255
    while n < a.width * a.height * .01 and top > 1: n += h[top]; top -= 1
    a = a.point(lambda v: min(255, int(v / max(top, 60) * 255 * 1.15))); s = min(CW / a.width, CH / a.height, (15500 / (a.width * a.height)) ** .5 * 1.0)
    return a.resize((max(1, round(a.width * s)), max(1, round(a.height * s))), Image.LANCZOS)
def main():
    have = {f.split(".")[0]: f for f in sorted(os.listdir(RAW))}; src = {r["id"]: r for r in csv.DictReader(open(os.path.join(ROOT, "work/logos/found.csv")))}
    use = [i for i in src if i in have and i not in NAME_ONLY]
    pics = {i: os.path.join(RAW, have[i]) for i in use}
    one = os.path.join(ROOT, "site/src/logo"); os.makedirs(one, exist_ok=True)
    for f in os.listdir(one): os.remove(os.path.join(one, f))
    rows, sheet, n = [], Image.new("L", (CW * COLS, CH * 12), 0), 0
    for i, r in src.items():
        a = mono(pics[i]) if pics.get(i) else None
        if a: x, y = n % COLS * CW, n // COLS * CH; sheet.paste(a, (x, y)); n += 1; im = Image.new("RGBA", a.size, INK + (0,)); im.putalpha(a); im.save(os.path.join(one, i + ".webp"), quality=70, alpha_quality=80, method=6)
        rows.append([i, *((x, y, *a.size, r["file"], r["page"], r["licence"], "") if a else ("", "", "", "", "", "", "", NAME_ONLY.get(i, "no logo file found")))])
    sheet = sheet.crop((0, 0, CW * COLS, CH * ((n + COLS - 1) // COLS))); im = Image.new("RGBA", sheet.size, INK + (0,)); im.putalpha(sheet); im.save(os.path.join(ROOT, "site/src/logos.webp"), quality=70, alpha_quality=80, method=6, exact=False)
    with open(os.path.join(ROOT, "data/logos.csv"), "w", newline="", encoding="utf-8") as f: w = csv.writer(f); w.writerow("company_id x y w h commons_file commons_page licence why_name_only".split()); w.writerows(rows)
    print(n, "logos,", len(rows) - n, "names,", os.path.getsize(os.path.join(ROOT, "site/src/logos.webp")) // 1000, "KB")
if __name__ == "__main__": main()
