"""Draw the picture shown when someone shares a link (site/src/share.png) and the phone icon (site/src/touch.png).
Usage: .venv/bin/python scripts/share_image.py CHROME_PROFILE_FOLDER. Build the site first, then build it again to copy the pictures in."""
import os, re, subprocess, sys, tempfile
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PUB = os.path.join(ROOT, "site", "public"); SRC = os.path.join(ROOT, "site", "src")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

def shoot(body, w, h, out, profile):
    page = os.path.join(PUB, "_share.html")
    open(page, "w", encoding="utf-8").write(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><link rel="stylesheet" href="style.css"><style>body{{display:block;width:{w}px;height:{h}px;min-height:0;overflow:hidden}}</style></head><body>{body}</body></html>')
    raw = os.path.join(tempfile.mkdtemp(), "x.png")
    try: subprocess.run([CHROME, "--headless=new", "--no-first-run", f"--user-data-dir={profile}", "--allow-file-access-from-files", "--force-prefers-reduced-motion", "--hide-scrollbars", "--virtual-time-budget=3000", f"--window-size={w},{h + 200}", f"--screenshot={raw}", "file://" + page.replace(" ", "%20")], check=True, capture_output=True, timeout=60)
    finally: os.remove(page)
    Image.open(raw).convert("RGB").crop((0, 0, w, h)).quantize(128).save(out, optimize=True)

if __name__ == "__main__":
    svg = re.search(r'<svg class="rail lg".*?</svg>', open(os.path.join(PUB, "index.html"), encoding="utf-8").read(), re.S)[0]
    svg = re.sub(r"<text.*?</text>", "", svg, flags=re.S).replace("<svg ", '<svg preserveAspectRatio="none" ', 1)
    shoot(f'''<div style="padding:60px 64px 0"><p style="font:700 34px/1 var(--head);margin:0">Promise Ledger</p>
<p style="font:700 62px/1.08 var(--head);letter-spacing:-.03em;margin:34px 0 0;max-width:1060px">What large companies promised, and what they reported later</p>
<p style="font:400 28px/1.35 var(--head);margin:20px 0 0;color:var(--soft)">Plastic, packaging, waste, water and nature</p></div>
<style>.rail{{display:block!important;width:1200px;height:270px;margin-top:26px}}</style><figure class="moves" style="margin:0">{svg}</figure>''', 1200, 630, os.path.join(SRC, "share.png"), sys.argv[1])
    icon = open(os.path.join(SRC, "icon.svg"), encoding="utf-8").read().replace('rx="7"', 'rx="0"')
    shoot(f"<style>svg{{display:block;width:180px;height:180px;max-width:none}}</style>{icon}", 180, 180, os.path.join(SRC, "touch.png"), sys.argv[1])
