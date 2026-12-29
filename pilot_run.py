"""Run the label reader on the known pairs and on the 1,000 random products."""
import json
from collections import Counter

from reader import DATA, ROOT, compare


def known():
    """The 47 pairs found through the API, with upload times from the cached search results."""
    prods = {}
    for f in (ROOT / "probe" / "cache").glob("search_*.json"):
        for p in json.loads(f.read_text(encoding="utf-8"))["products"]:
            prods[p["code"]] = p
    out = {}
    for x in json.loads((ROOT / "probe" / "stage2.json").read_text(encoding="utf-8")):
        if x["result"] == "pair":
            images = prods[x["code"]]["images"]
            times = {i: int(float(images[i]["uploaded_t"])) for i in (x["old"], x["new"])}
            out[x["code"]] = {"current": {x["key"]: x["new"]}, "older": [x["old"]], "times": times}
    return out


def run(name, products):
    comparable, flags = 0, []
    for code, p in products.items():
        ok, f = compare(code, sorted(set(p["current"].values())), p["older"], p["times"])
        comparable += ok
        flags += f
    flagged = len({f["code"] for f in flags})
    print(f"{name}: {len(products)} products, {comparable} comparable, {flagged} flagged")
    print("  by allergen", dict(Counter(f["allergen"] for f in flags)))
    (DATA / f"flags_{name}.json").write_text(json.dumps(flags, indent=1, ensure_ascii=False), encoding="utf-8")
    return flags


if __name__ == "__main__":
    for f in run("known", known()):
        print(" ", f["code"], f["allergen"], f["kind"], f["years"])
    run("random", json.loads((DATA / "pilot.json").read_text(encoding="utf-8")))
