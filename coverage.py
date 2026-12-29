"""Which of the sampled popular products are absent from the Hugging Face product file?"""
import glob
import json
import statistics
from collections import Counter

import duckdb

prods = {}
for f in glob.glob("probe/cache/search_*.json"):
    for p in json.load(open(f, encoding="utf-8"))["products"]:
        prods[p["code"]] = p
con = duckdb.connect()
have = {r[0] for r in con.execute(
    "SELECT code FROM read_parquet('data/food.parquet') WHERE code IN (SELECT unnest(?))", [list(prods)]).fetchall()}
for name, group in (("present", [c for c in prods if c in have]), ("missing", [c for c in prods if c not in have])):
    g = [prods[c] for c in group]
    print(name, len(g),
          "median rev", statistics.median(int(p.get("rev") or 0) for p in g),
          "median images", statistics.median(len(p.get("images") or {}) for p in g),
          "code lengths", Counter(len(c) for c in group).most_common(3),
          "first digits", Counter(c[0] for c in group).most_common(10))
stripped = [c.lstrip("0") for c in prods if c not in have]
print("found after stripping zeros", con.execute(
    "SELECT count(*) FROM read_parquet('data/food.parquet') WHERE ltrim(code,'0') IN (SELECT unnest(?))", [stripped]).fetchone()[0])
print("row groups / code range", con.execute(
    "SELECT min(code), max(code) FROM read_parquet('data/food.parquet') WHERE length(code)=13").fetchone())
