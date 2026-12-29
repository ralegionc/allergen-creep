"""Second check, one label at a time: the model never sees the older and newer label together.

python judge_one.py --smoke   invented labels, for wording and timing
python judge_one.py           the 50 hand-judged flags, resumable
python judge_one.py --score   compare with the verdicts
"""
import json
import re
import sys
import time
import urllib.request

from judge import MODEL, STATUS, rows
from reader import DATA, fold

OUT = DATA / "judged_one.json"

PROMPT = """A photo of a food label was read by a text scanner, so words may be misspelled or run together, and \
accents are missing. The label can be in any language.

Decide the status of one allergen group in the food itself:
- "ingredient": the food is made with it, including inside a compound ingredient or under a misspelled or joined-up word
- "warning_only": it appears only as a may-contain, traces or shared-factory warning
- "absent": it is not in the food (also when the label says free from it, or names it only in serving or cooking advice)
- "unreadable": the text is too damaged to tell
Quote the words you relied on, copied exactly from the label, or "" if none.

LABEL:
{label}

Allergen group to check: {allergen}"""

SCHEMA = {"type": "object", "required": ["quote", "status"],
          "properties": {"quote": {"type": "string", "maxLength": 80}, "status": STATUS}}


def squash(s):
    return re.sub(r"[^a-z0-9]", "", fold(s))


def ask(allergen, label):
    body = {"model": MODEL, "stream": False, "think": False, "format": SCHEMA, "keep_alive": "10m",
            "options": {"temperature": 0, "seed": 0, "num_ctx": 4096, "num_thread": 6, "num_predict": 120},
            "messages": [{"role": "user", "content": PROMPT.format(allergen=allergen, label=label)}]}
    req = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        a = json.loads(json.load(r)["message"]["content"])
    q = squash(a["quote"])
    a["quote_ok"] = bool(q) and q in squash(label)
    return a


def drops_new(a):
    """The newer label does not have it as an ingredient."""
    return a["status"] in ("absent", "warning_only")


def drops_old(a):
    """The older label already had it, shown by words really on that label."""
    return a["status"] == "ingredient" and a["quote_ok"]


def judge(r):
    new = ask(r["allergen"], r["new"])
    # the older label cannot change the answer once the newer one has ruled the flag out
    old = None if drops_new(new) else ask(r["allergen"], r["old"])
    return {"new": new, "old": old, "keep": old is not None and not drops_old(old)}


def score(done):
    data = [r for r in rows() if r["id"] in done]
    key = lambda r: (r["sample"], r["code"])
    for sample in ("first", "second", "both"):
        d = [r for r in data if sample in (r["sample"], "both")]
        real = {key(r) for r in d if r["real"]}
        kept = {key(r) for r in d if done[r["id"]]["keep"]}
        found = {key(r) for r in d if r["real"] and done[r["id"]]["keep"]}
        print(f"{sample}: {len(d)} rows, {len({key(r) for r in d})} products -> kept {len(kept)}, "
              f"real found {len(found)}/{len(real)}, precision {len(found)}/{len(kept)}")
    for r in data:
        a = done[r["id"]]
        if a["keep"] != r["real"]:
            print("  WRONG", r["id"], "truth", "real" if r["real"] else "false", "|", r["reason"],
                  "\n     new", a["new"], "\n     old", a["old"])
    asked = [x for r in data for x in (done[r["id"]]["new"], done[r["id"]]["old"]) if x]
    bad = [x for x in asked if x["quote"] and not x["quote_ok"]]
    print(f"{len(asked)} labels read, {len(bad)} quotes not on the label")


SMOKE = [("milk", "ingredients: rice flour, sugar, sunflower oil, salt, vanilla. may contain milk.", "warning_only"),
         ("milk", "ingredients: rice flour, sugar, palm oil, whey powder, salt, vanilla.", "ingredient"),
         ("egg", "zutaten: reis, wasser, salz. mit einem spiegelei servieren.", "absent")]

if __name__ == "__main__":
    done = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    if "--smoke" in sys.argv:
        for allergen, label, want in SMOKE:
            t = time.time()
            print(ask(allergen, label), "want", want, f"{time.time() - t:.0f}s", flush=True)
    elif "--score" in sys.argv:
        score(done)
    else:
        for n, r in enumerate(rows(), 1):
            if r["id"] in done:
                continue
            t = time.time()
            try:
                done[r["id"]] = judge(r)
            except (OSError, ValueError) as e:
                print(n, r["id"], "failed", e, flush=True)
                continue
            OUT.write_text(json.dumps(done, indent=1, ensure_ascii=False), encoding="utf-8")
            print(n, r["id"], f"{time.time() - t:.0f}s", flush=True)
