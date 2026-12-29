"""Cut the old and new ingredient lists out of the photos behind each flag, upright and at readable size.

python crops.py NAME   reads data/flags_NAME_v3.json, writes data/crops_NAME/<code>_old.png and _new.png
Photos are held in memory only. The words that raised the flag are boxed in red.
"""
import gzip
import io
import json
import math
import re
import statistics
import sys
import urllib.request
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

from PIL import Image, ImageDraw

from pilot_fetch import BUCKET, UA, folder
from reader import ALLERGENS, DATA, DECOYS, fold, split_traces

WORD = 17  # target height of a word in pixels
Image.MAX_IMAGE_PIXELS = None


def squash(s):
    return re.sub(r"[^a-z0-9]", "", fold(s))


def hits_for(allergen, text):
    """The words in an ingredient list that name this allergen."""
    return {squash(m.group(0)) for m in ALLERGENS[allergen].finditer(DECOYS.sub(" ", split_traces(text)[0]))}


def photo(code, img, hosts):
    for n, host in enumerate(hosts, 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{host}{folder(code)}/{img}.jpg", headers={"User-Agent": UA}), timeout=120) as r:
                return Image.open(io.BytesIO(r.read())).convert("RGB")
        except OSError:  # missing there, or the server didn't answer
            if n == len(hosts):
                raise


def crop(code, img, section, hits, out, hosts=(BUCKET,)):
    d = json.load(gzip.open(DATA / "ocr" / code / f"{img}.json.gz", "rt", encoding="utf-8"))["responses"][0]
    W = [(squash(w["description"]), [(v.get("x", 0), v.get("y", 0)) for v in w["boundingPoly"]["vertices"]])
         for w in d["textAnnotations"][1:]]
    text, start = "", []
    for w, _ in W:
        start.append(len(text))
        text += w
    want = squash(section)
    a = next((text.find(want[:n]) for n in (60, 40, 25, 15) if text.find(want[:n]) >= 0), 0)
    b = a + len(want)
    inside = [k for k, s in enumerate(start) if a <= s < b]
    boxed = [k for k in inside if any(h in text[start[k]:start[k] + len(W[k][0])] or
                                      (W[k][0] and len(W[k][0]) > 2 and W[k][0] in h) for h in hits)]
    if boxed and len(inside) > 130:
        inside = [k for k in inside if boxed[0] - 70 <= k <= boxed[-1] + 35]
    im = photo(code, img, hosts)
    page = ((d.get("fullTextAnnotation") or {}).get("pages") or [{}])[0]
    f = im.width / page["width"] if page.get("width") else 1
    long = [W[k][1] for k in inside if len(W[k][0]) >= 4] or [W[k][1] for k in inside]
    ang = statistics.median(math.atan2(p[1][1] - p[0][1], p[1][0] - p[0][0]) for p in long)
    high = statistics.median(math.dist(p[0], p[3]) for p in long) * f
    c, s = math.cos(-ang), math.sin(-ang)
    turn = lambda x, y: (x * f * c - y * f * s, x * f * s + y * f * c)
    P = [turn(*v) for k in inside for v in W[k][1]]
    m = high * 1.2
    x0, y0 = min(p[0] for p in P) - m, min(p[1] for p in P) - m
    x1, y1 = max(p[0] for p in P) + m, max(p[1] for p in P) + m
    z = min(WORD / high, 1450 / (x1 - x0), 620 / (y1 - y0))
    # output pixel -> photo pixel: undo the scale and shift, then the turn
    A = (c / z, s / z, x0 * c + y0 * s, -s / z, c / z, -x0 * s + y0 * c)
    size = (max(1, int((x1 - x0) * z)), max(1, int((y1 - y0) * z)))
    if z < 0.6:
        k = max(1, int(1 / z / 1.5))
        im = im.reduce(k)
        A = tuple(v / k for v in A)
    o = im.transform(size, Image.AFFINE, A, Image.BICUBIC, fillcolor="grey")
    g = ImageDraw.Draw(o)
    for k in boxed:
        q = [turn(*v) for v in W[k][1]]
        q = [((x - x0) * z, (y - y0) * z) for x, y in q]
        g.line([*q, q[0]], fill="red", width=1)
    o.save(out)


def one(job):
    code, fs, dest = job
    done = []
    for side in ("old", "new"):
        for img in sorted({f[side] for f in fs}):
            out = dest / f"{code}_{side}_{img}.png"
            if out.exists():
                continue
            f = next(f for f in fs if f[side] == img)
            hits = set()
            if side == "new":
                for g in fs:
                    hits |= hits_for(g["allergen"], g["new_text"])
            try:
                crop(code, img, f[f"{side}_text"], hits, out)
            except Exception as e:  # one bad photo must not stop the rest
                done.append(f"{code} {side} {img}: {type(e).__name__} {e}")
    return done


if __name__ == "__main__":
    name = sys.argv[1]
    F = json.loads((DATA / f"flags_{name}_v3.json").read_text(encoding="utf-8"))
    by = defaultdict(list)
    for f in F:
        by[f["code"]].append(f)
    dest = DATA / f"crops_{name}"
    dest.mkdir(exist_ok=True)
    codes = list(by)[:int(sys.argv[2])] if len(sys.argv) > 2 else list(by)
    with ProcessPoolExecutor(8) as ex:
        bad = [m for r in ex.map(one, [(c, by[c], dest) for c in codes]) for m in r]
    print(len(codes), "products", len(list(dest.glob("*.png"))), "crops;", len(bad), "failed", *bad[:10], sep="\n")
