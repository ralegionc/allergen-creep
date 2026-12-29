"""Photo verdicts for the 10,000-product sample (numbers = product order on the sheets), written to verdicts_big.csv,
then the results asked for in TEST6.md."""
import csv
import json
import math
import statistics
from collections import Counter

from reader import DATA

F = json.loads((DATA / "flags_big_v3.json").read_text(encoding="utf-8"))
comparable = json.loads((DATA / "comparable_big_v3.json").read_text(encoding="utf-8"))
num = {c: n for n, c in enumerate(dict.fromkeys(f["code"] for f in F), 1)}

REAL = {9: "milk chocolate chips added", 12: "chopped peanuts replaced almonds", 14: "sunflower lecithin became soy",
        15: "", 17: "wheat starch added", 18: "", 25: "sunflower lecithin became soy", 26: "", 29: "",
        31: "sunflower lecithin became soy", 34: "sunflower lecithin became soy", 35: "sunflower lecithin became soy",
        38: "celery juice added", 40: "", 42: "soy protein added", 43: "soy sauce and sesame oil added",
        49: "skimmed milk replaced egg white", 50: "baby cereal went from rice to 35% wheat; an older photo of the box warns of gluten",
        51: "", 52: "", 53: "sunflower lecithin became soy", 54: "", 56: "egg added", 57: "butter replaced palm fat",
        58: "sunflower lecithin became soy", 59: "wheat flour replaced maize starch", 64: "sodium disulphite added",
        65: "sunflower lecithin became soy", 67: "wheat starch added", 69: "sunflower lecithin became soy",
        72: "skimmed milk powder added", 86: "oat flour added; both labels say gluten free", 96: "soy lecithin added",
        101: "", 109: "sodium metabisulphite added", 110: "", 115: "soybean oil added, label now says contains soy",
        132: "sunflower lecithin became soy", 141: "whole egg powder added", 146: "sesame added", 149: "",
        151: "sunflower lecithin became soy", 152: "mustard added", 153: "mustard flour added",
        154: "soybean oil added to the oil blend", 157: "skimmed milk powder added", 160: "",
        167: "egg added; box went from egg free to new recipe contains eggs"}
# real under the rule, but the older label had a vaguer name for what may be the same ingredient
LABEL = {15: "lecithin, source not given", 18: "lecithin, source not given", 26: "lecithin, source not given",
         29: "potato powder", 40: "cheese, preservative not given", 51: "glucose syrup, source not given",
         52: "flavourings", 54: "natural flavouring", 101: "emulsifier 322", 110: "chocolate, contents not given",
         149: "lecithin, source not given", 160: "emulsifier 322"}
WARNED = {9, 12, 14, 18, 31, 34, 35, 40, 42, 50, 52, 53, 54, 56, 57, 59, 72, 110, 141, 149, 151, 154, 157}
CUT = {152, 153, 167}  # older photo does not show whether there was a warning
UNCLEAR = {128: "older label cut off just before '... powder', where the newer one has egg powder",
           173: "older label folded over the oil list, where the newer one has sesame oil",
           174: "older photo ends before the last ingredients, where the newer one has sesame oil"}
FLAVOURS = {116, 119, 168, 170}
TRACE = {2, 6, 10, 11, 21, 23, 24, 27, 45, 46, 47, 55, 66, 70, 75, 77, 78, 80, 84, 95, 104, 105, 107, 111, 112, 113, 123,
         126, 138, 142, 144, 145, 150, 155, 159, 163, 169, 171}
FREE = {13, 92, 108, 125, 156, 164, 177}
WORD = {8, 79, 88, 102, 124, 143, 148, 166}
PRESENT = set(num.values()) - set(REAL) - set(UNCLEAR) - FLAVOURS - TRACE - FREE - WORD
groups = [set(REAL), set(UNCLEAR), FLAVOURS, TRACE, FREE, WORD, PRESENT]
assert sum(map(len, groups)) == len(num) == len(set().union(*groups)), "a product is in two groups or none"
assert set(LABEL) <= set(REAL) and WARNED <= set(REAL) and CUT <= set(REAL) and not CUT & WARNED
assert all(REAL[n] or n in LABEL for n in REAL)

rows = []
for f in F:
    n = num[f["code"]]
    if n in REAL:
        v, why = "real", REAL[n] or f"possibly only new labelling: older label said {LABEL[n]}"
    elif n in UNCLEAR:
        v, why = "unclear", UNCLEAR[n]
    else:
        v = "false"
        why = ("different flavours or a multipack" if n in FLAVOURS else "warning only" if n in TRACE else
               "free-from claim" if n in FREE else "word is not that allergen as an ingredient" if n in WORD else
               "older label already lists it")
    rows.append([f["code"], f["allergen"], f["old"], f["new"], f["years"], v,
                 "" if v != "real" else "not shown" if n in CUT else "yes" if n in WARNED else "no",
                 "yes" if n in LABEL else "", "photo", why])
with open("verdicts_big.csv", "w", newline="", encoding="utf-8") as h:
    w = csv.writer(h)
    w.writerow("code,allergen,old_image,new_image,years,verdict,older_label_warned,maybe_labelling_only,checked_by,reason".split(","))
    w.writerows(rows)


def wilson(k, n, z=1.96):
    p, d = k / n, 1 + z * z / n
    m, h = p + z * z / 2 / n, z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n)
    return f"{k}/{n} = {100 * p:.2f}% ({100 * (m - h) / d:.2f} to {100 * (m + h) / d:.2f}%)"


N = len(comparable)
print("comparable", N, "| flagged", len(num), "| rows", len(F))
print("real", wilson(len(REAL), N))
print("real without possible relabelling", wilson(len(REAL) - len(LABEL), N))
print("real plus unclear", wilson(len(REAL) + len(UNCLEAR), N))
print("flags that were real", wilson(len(REAL), len(num)))
print("groups: unclear, flavours, trace, free, word, present", [len(g) for g in groups[1:]])
print("warned", len(WARNED), "not", len(set(REAL) - WARNED - CUT), "not shown", len(CUT))
r = [x for x in rows if x[5] == "real"]
print("allergens", Counter(x[1] for x in r).most_common())
print("firm allergens", Counter(x[1] for x in r if not x[7]).most_common())
y = {x[0]: x[4] for x in r}
print("years: median", statistics.median(y.values()), "range", min(y.values()), max(y.values()))
print("comparable sample:", str(comparable[0] if isinstance(comparable, list) else list(comparable.items())[0])[:300])
print("sunflower to soy", sum("sunflower lecithin became" in v for v in REAL.values()))
