"""python test_watcher.py : the app's comparison must match the reader measured in TEST6.md, on the files already in data/."""
import csv
import json
import random
import re
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

import reader
import watcher
from reader import DATA, YEAR

# Each label is compared three times here, so parse it once.
for name, size in (("ocr_text", 256), ("sections", 1024), ("words", 4096)):
    setattr(reader, name, lru_cache(maxsize=size)(getattr(reader, name)))


def one(item):
    code, p = item
    current = sorted(set(p["current"].values()))
    ok, flags = reader.compare(code, current, p["older"], p["times"])
    a = {(f["allergen"], f["old"], f["new"], f["kind"] != "new") for f in flags}
    app = lambda: watcher.compare(code, current, p["times"], YEAR)
    rows = lambda pairs: {(k, o, n, w) for o, n, _, _, g in pairs for k, w in g.items()}
    after = {k for k, *_ in rows(app())}
    kept, watcher.FREE_OF = watcher.FREE_OF, re.compile(r"(?!)")  # without the app's one addition it must be identical
    try:
        pairs = app()
    finally:
        watcher.FREE_OF = kept
    return code, ok == bool(pairs) and a == rows(pairs), sorted(after), sorted({k for k, *_ in a} ^ after)


def test_same_as_reader():
    if not (DATA / "big.json").exists():
        print("skipped: the study's data is not here")
        return
    big = json.loads((DATA / "big.json").read_text(encoding="utf-8"))
    flagged = {f["code"] for f in json.loads((DATA / "flags_big_v3.json").read_text(encoding="utf-8"))}
    others = random.Random(3).sample(sorted(set(big) - flagged), 1500)
    with ProcessPoolExecutor(6) as ex:
        out = list(ex.map(one, [(c, big[c]) for c in [*sorted(flagged), *others]], chunksize=20))
    bad = [c for c, same, *_ in out if not same]
    assert not bad, f"{len(bad)} differ: {bad[:5]}"
    got = {(c, a) for c, _, al, _ in out for a in al}
    with open("verdicts_big.csv", encoding="utf-8") as h:
        real = {(r["code"], r["allergen"]) for r in csv.DictReader(h) if r["verdict"] == "real"}
    assert real <= got and len(real) == 50, (len(real), real - got)
    print("same as the reader on", len(out), "products; all", len(real), "confirmed changes found;",
          "alerts changed by the free-of rule:", [(c, d) for c, *_, d in out if d])


def test_barcodes():
    f = watcher.barcodes
    assert f("0 85002 19058 97\n3288131500102, 20080662") == ["0850021905897", "3288131500102", "20080662"]
    assert f("3288131500102 0850021905897") == ["3288131500102", "0850021905897"]
    assert f("milk 12 345") == [] and f("20080662\n20080662") == ["20080662"]
    assert watcher.check_digit_ok("0850021905897") and not watcher.check_digit_ok("0850021905898")


if __name__ == "__main__":
    test_barcodes()
    test_same_as_reader()
