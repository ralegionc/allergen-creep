"""Print old vs current data and photo URLs for pairs whose allergen tags gained something."""
import json

from stage1 import load

prods = load()
for x in json.load(open("stage2.json")):
    if x["result"] != "pair" or not set(x["new_allergens"] or []) - set(x["old_allergens"] or []):
        continue
    code = x["code"]
    old = json.load(open(f"cache/rev_{code}_{x['rev']}.json", encoding="utf-8"))["product"]
    z = code.zfill(13)
    base = f"https://images.openfoodfacts.org/images/products/{z[:3]}/{z[3:6]}/{z[6:9]}/{z[9:]}/"
    print("\n==", code, x["country"], "old tags", x["old_allergens"], "-> new", x["new_allergens"])
    print(" old text:", repr((old.get("ingredients_text") or "")[:300]))
    print(" old crop", base + f"{x['key']}.{old['images'][x['key']].get('rev')}.full.jpg")
    print(" new crop", base + f"{x['key']}.{prods[code][1]['images'][x['key']].get('rev')}.full.jpg")
