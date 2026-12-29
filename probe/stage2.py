"""For a random sample of candidates, bisect old revisions for an ingredient photo a year or more older."""
import json
import random
import urllib.error

from sample import get
from stage1 import YEAR, load, raw_times, summarise

PER_COUNTRY = 30
MAX_REQUESTS = 4


def ing(images):
    return {k: str(v["imgid"]) for k, v in images.items() if k.startswith("ingredients") and v.get("imgid")}


def check(code, p):
    times = raw_times(p["images"])
    now = {k: i for k, i in ing(p["images"]).items() if i in times}
    cutoff = max(times[i] for i in now.values()) - YEAR
    lo, hi = 1, int(p["rev"])
    for _ in range(MAX_REQUESTS):
        rev = (lo + hi) // 2
        url = (f"https://world.openfoodfacts.org/api/v2/product/{code}.json?rev={rev}"
               "&fields=code,rev,last_modified_t,images,allergens_tags,ingredients_text")
        try:
            d = get(url, f"rev_{code}_{rev}.json", gap=6)
        except urllib.error.HTTPError as e:
            return {"result": f"http {e.code}"}
        old = (d or {}).get("product") or {}
        when = old.get("last_modified_t")
        if not when:
            return {"result": "unreadable revision"}
        old_ing = ing(old.get("images") or {})
        if int(when) > cutoff:
            hi = rev
        elif not old_ing:
            lo = rev
        else:
            for key, imgid in old_ing.items():
                if key in now and imgid != now[key] and imgid in times and times[now[key]] - times[imgid] >= YEAR:
                    return {"result": "pair", "key": key, "old": imgid, "new": now[key], "rev": rev,
                            "years": round((times[now[key]] - times[imgid]) / YEAR, 1),
                            "old_allergens": old.get("allergens_tags"), "new_allergens": p.get("allergens_tags")}
            return {"result": "same photo or other language"}
    return {"result": "not reached"}


if __name__ == "__main__":
    prods = load()
    rng = random.Random(0)
    out = []
    for country in ("united-states", "france"):
        cands = sorted(c for c, (k, p) in prods.items() if k == country and summarise(p)["candidate"] and p.get("rev"))
        for n, code in enumerate(rng.sample(cands, PER_COUNTRY), 1):
            r = {"code": code, "country": country, **check(code, prods[code][1])}
            out.append(r)
            print(country, n, code, r["result"], r.get("years", ""), flush=True)
            json.dump(out, open("stage2.json", "w", encoding="utf-8"), indent=1)
