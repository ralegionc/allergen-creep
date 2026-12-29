"""Run the reader over a sample in parallel: python run_reader.py NAME  (reads data/NAME.json, writes data/flags_NAME_v3.json and data/comparable_NAME_v3.json)"""
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

import reader
from reader import DATA

# Each label file is opened and split once per process instead of on every use.
for name, size in (("ocr_text", 256), ("sections", 1024), ("words", 4096)):
    setattr(reader, name, lru_cache(maxsize=size)(getattr(reader, name)))


def one(item):
    code, p = item
    ok, flags = reader.compare(code, sorted(set(p["current"].values())), p["older"], p["times"])
    return code, ok, flags


def run(products):
    with ProcessPoolExecutor(6) as ex:
        return list(ex.map(one, products.items(), chunksize=10))


if __name__ == "__main__":
    name = sys.argv[1]
    out = run(json.loads((DATA / f"{name}.json").read_text(encoding="utf-8")))
    flags = [f for _, _, fs in out for f in fs]
    (DATA / f"flags_{name}_v3.json").write_text(json.dumps(flags, indent=1, ensure_ascii=False), encoding="utf-8")
    (DATA / f"comparable_{name}_v3.json").write_text(json.dumps([c for c, ok, _ in out if ok]), encoding="utf-8")
    print(name, len(out), "products", sum(ok for _, ok, _ in out), "comparable", len({f["code"] for f in flags}), "flagged",
          len(flags), "rows", dict(Counter(f["allergen"] for f in flags)))
