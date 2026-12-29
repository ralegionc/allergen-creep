"""Draw 200 unflagged products and lay out what changed between their old and new ingredient lists.

python missed.py          draw the sample, write data/missed.json and data/missed_*.txt
python missed.py CODE..   print both lists in full
"""
import difflib
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

import reader
from reader import DATA, YEAR

# Same reader, but each label file is opened and split once per process instead of on every use.
reader.ocr_text = lru_cache(maxsize=256)(reader.ocr_text)
reader.sections = lru_cache(maxsize=1024)(reader.sections)
reader.words = lru_cache(maxsize=4096)(reader.words)
from reader import compare, ocr_text, same_list, sections, words  # noqa: E402

WIDE = 1500


def wide(code, img, s):
    return next((w for w in sections(ocr_text(code, img) or "", WIDE) if w.startswith(s)), s)


def pair(code, p):
    """The matched old and new list sharing the most words, using the reader's own matching."""
    best = None
    for cur in sorted(set(p["current"].values())):
        for new in sections(ocr_text(code, cur) or ""):
            for old_id in sorted(p["older"], key=lambda i: p["times"][i]):
                if p["times"][cur] - p["times"][old_id] < YEAR:
                    continue
                for old in sections(ocr_text(code, old_id) or ""):
                    if same_list(old, new):
                        n = len(words(old) & words(new))
                        if best is None or n > best[0]:
                            best = (n, old_id, cur, old, new)
    _, old_id, cur, old, new = best
    return {"code": code, "old": old_id, "new": cur, "years": round((p["times"][cur] - p["times"][old_id]) / YEAR, 1),
            "old_text": wide(code, old_id, old), "new_text": wide(code, cur, new)}


def diff(a, b, ctx=2):
    """Changes only: +added+ and -removed- words, with a little context."""
    a, b = a.split(), b.split()
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            run = b[j1:j2]
            out.append(" ".join(run) if len(run) <= 2 * ctx else " ".join(run[:ctx]) + " .. " + " ".join(run[-ctx:]))
        else:
            if i2 > i1:
                out.append("{-" + " ".join(a[i1:i2]) + "-}")
            if j2 > j1:
                out.append("{+" + " ".join(b[j1:j2]) + "+}")
    return " ".join(out)


def unflagged(item):
    code, p = item
    ok, flags = compare(code, sorted(set(p["current"].values())), p["older"], p["times"])
    return code, ok, bool(flags)


if __name__ == "__main__":
    if sys.argv[1:]:
        S = {r["code"]: r for r in json.loads((DATA / "missed.json").read_text(encoding="utf-8"))}
        for c in sys.argv[1:]:
            r = S[c]
            print(f"## {c} {r['years']}y\nOLD {r['old']}: {r['old_text']}\nNEW {r['new']}: {r['new_text']}\n")
        raise SystemExit
    pop = {}
    with ProcessPoolExecutor(6) as ex:
        for sample in ("pilot", "test2"):
            P = json.loads((DATA / f"{sample}.json").read_text(encoding="utf-8"))
            done = list(ex.map(unflagged, P.items(), chunksize=10))
            pop.update({c: P[c] for c, ok, f in done if ok and not f})
            print(sample, "comparable", sum(ok for _, ok, _ in done), "flagged", sum(f for *_, f in done), flush=True)
        print("unflagged", len(pop), flush=True)
        codes = random.Random(5).sample(sorted(pop), 200)
        S = list(ex.map(pair, codes, [pop[c] for c in codes], chunksize=5))
    (DATA / "missed.json").write_text(json.dumps(S, indent=1, ensure_ascii=False), encoding="utf-8")
    lines = [f"{n}. {r['code']} | {diff(r['old_text'], r['new_text'])}" for n, r in enumerate(S, 1)]
    for k in range(4):
        (DATA / f"missed_{k + 1}.txt").write_text("\n".join(lines[k * 50:k * 50 + 50]), encoding="utf-8")
    print("drawn", len(S), "sizes", [sum(map(len, lines[k * 50:k * 50 + 50])) for k in range(4)])
