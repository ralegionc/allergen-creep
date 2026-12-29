"""Lay the crops out on numbered sheets, old label above new, to read the flags by eye: python sheets.py NAME"""
import json
import sys
from collections import defaultdict

from PIL import Image, ImageDraw, ImageFont

from reader import DATA

name = sys.argv[1]
W, H = 1500, 1500
font = ImageFont.truetype("arial.ttf", 17)
src, dest = DATA / f"crops_{name}", DATA / f"sheets_{name}"
dest.mkdir(exist_ok=True)
for old in dest.glob("sheet_*.png"):
    old.unlink()
by = defaultdict(list)
for f in json.loads((DATA / f"flags_{name}_v3.json").read_text(encoding="utf-8")):
    by[f["code"]].append(f)
blocks = []
for n, (code, fs) in enumerate(by.items(), 1):
    ims = [(s, Image.open(p)) for s in ("old", "new") for p in sorted(src.glob(f"{code}_{s}_*.png"))]
    if not ims:
        print("no crops", code)
        continue
    # side by side when both fit, otherwise stacked
    wide = sum(i.width for _, i in ims) + 10 * len(ims) <= W
    h = 26 + (max(i.height for _, i in ims) if wide else sum(i.height + 6 for _, i in ims))
    b = Image.new("RGB", (W, h), "white")
    d = ImageDraw.Draw(b)
    d.text((4, 3), f"#{n}  {code}  " + ", ".join(f["allergen"] for f in fs) + "   " + " | ".join(s for s, _ in ims), "blue", font)
    x, y = 0, 26
    for s, i in ims:
        b.paste(i, (x, y))
        d.rectangle([x, y, x + i.width, y + i.height], outline="blue" if s == "old" else "green", width=2)
        if wide:
            x += i.width + 10
        else:
            y += i.height + 6
    blocks.append(b)
sheet, y, k, index = Image.new("RGB", (W, H), "white"), 0, 1, []
for b in blocks:
    if y and y + b.height > H:
        sheet.crop((0, 0, W, y)).save(dest / f"sheet_{k:02d}.png")
        sheet, y, k = Image.new("RGB", (W, H), "white"), 0, k + 1
    sheet.paste(b, (0, y))
    y += b.height + 6
sheet.crop((0, 0, W, y)).save(dest / f"sheet_{k:02d}.png")
print(len(blocks), "products on", k, "sheets")
