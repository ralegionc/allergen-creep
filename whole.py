"""Whole photos, upright, old beside new, for flags the crops could not settle: python whole.py NAME CODE..."""
import gzip, io, json, math, statistics, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from pilot_fetch import BUCKET, UA, folder
from reader import DATA

name, codes = sys.argv[1], sys.argv[2:]
dest = DATA / f"whole_{name}"
dest.mkdir(exist_ok=True)
F = json.loads((DATA / f"flags_{name}_v3.json").read_text(encoding="utf-8"))

def photo(code, img):
    d = json.load(gzip.open(DATA / "ocr" / code / f"{img}.json.gz", "rt", encoding="utf-8"))["responses"][0]
    a = [math.atan2(v[1].get("y", 0) - v[0].get("y", 0), v[1].get("x", 0) - v[0].get("x", 0))
         for w in d["textAnnotations"][1:] if len(w["description"]) > 3 for v in [w["boundingPoly"]["vertices"]]]
    with urllib.request.urlopen(urllib.request.Request(f"{BUCKET}{folder(code)}/{img}.jpg", headers={"User-Agent": UA}), timeout=120) as r:
        im = Image.open(io.BytesIO(r.read())).convert("RGB")
    turn = round(math.degrees(statistics.median(a)) / 90) * 90 if a else 0
    im = im.rotate(turn, expand=True)
    im.thumbnail((1000, 1300))
    return im

def one(code):
    fs = [f for f in F if f["code"] == code]
    ims = [photo(code, i) for i in [*sorted({f["old"] for f in fs}), *sorted({f["new"] for f in fs})]]
    b = Image.new("RGB", (sum(i.width + 10 for i in ims), max(i.height for i in ims)), "white")
    x = 0
    for i in ims:
        b.paste(i, (x, 0))
        x += i.width + 10
    b.save(dest / f"{code}.png")

with ThreadPoolExecutor(8) as ex:
    list(ex.map(one, codes))
print("saved", len(codes))
