"""Upper bound from current records: an older upload exists, a year or more before the current ingredient photo."""
import glob
import json
import statistics
from collections import Counter

YEAR = 365 * 86400


def load():
    out = {}
    for f in glob.glob("cache/search_*.json"):
        country = f.split("search_")[1].rsplit("_", 1)[0]
        for p in json.load(open(f, encoding="utf-8"))["products"]:
            out.setdefault(p["code"], (country, p))
    return out


def raw_times(images):
    return {k: int(float(v["uploaded_t"])) for k, v in images.items() if k.isdigit() and v.get("uploaded_t")}


def ingredient_ids(images):
    return {str(v["imgid"]) for k, v in images.items() if k.startswith("ingredients") and v.get("imgid")}


def summarise(p):
    im = p.get("images") or {}
    times = raw_times(im)
    cur = [times[i] for i in ingredient_ids(im) if i in times]
    if not cur:
        return {"photo": False, "candidate": False, "n": len(times)}
    newest = max(cur)
    older = [t for t in times.values() if newest - t >= YEAR]
    return {"photo": True, "candidate": bool(older), "n": len(times)}


if __name__ == "__main__":
    prods = load()
    tot = Counter()
    for code, (country, p) in prods.items():
        s = summarise(p)
        for c in (country, "all"):
            tot[c, "products"] += 1
            tot[c, "photo"] += s["photo"]
            tot[c, "candidate"] += s["candidate"]
    for c in ("united-states", "france", "all"):
        n, ph, cd = tot[c, "products"], tot[c, "photo"], tot[c, "candidate"]
        print(f"{c}: {n} products, ingredient photo {ph} ({ph/n:.0%}), older upload >=1y {cd} ({cd/n:.0%})")
    print("median uploads per product", statistics.median(summarise(p)["n"] for _, p in prods.values()))
    print("schema check", Counter(tuple(sorted(k for k in (p.get('images') or {}) if k in ('selected', 'uploaded'))) for _, p in prods.values()))
