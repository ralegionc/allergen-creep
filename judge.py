"""Second check: a local language model reads both ingredient lists behind each flag.

python judge.py --smoke   one invented example, for timing
python judge.py           the 50 hand-judged flags, resumable
python judge.py --score   compare with the verdicts
"""
import csv
import json
import sys
import time
import urllib.request

from reader import DATA, ROOT, ocr_text, sections

MODEL = "qwen3.5:9b"
LIMIT = 1500
OUT = DATA / "judged.json"

PROMPT = """Two photos of a food label with the same barcode were read by a text scanner, so words may be misspelled \
or run together, and accents are missing. The labels can be in any language.

For each label, decide the status of one allergen group in the food itself:
- "ingredient": the food is made with it, including inside a compound ingredient or under a misspelled or joined-up word
- "warning_only": it appears only as a may-contain, traces or shared-factory warning
- "absent": it is not in the food (also when the label says free from it, or names it only in serving or cooking advice)
- "unreadable": the text is too damaged to tell
Quote the words you relied on, or "" if none.
Then set same_product: true if both are the same kind of food in the same flavour, even if the recipe or amounts \
changed; false only if they are clearly different foods or flavours.

OLDER LABEL:
{old}

NEWER LABEL:
{new}

Allergen group to check: {allergen}"""

STATUS = {"type": "string", "enum": ["ingredient", "warning_only", "absent", "unreadable"]}
SCHEMA = {
    "type": "object",
    "properties": {
        "older_quote": {"type": "string", "maxLength": 80}, "older_status": STATUS,
        "newer_quote": {"type": "string", "maxLength": 80}, "newer_status": STATUS,
        "same_product": {"type": "boolean"}},
    "required": ["older_quote", "older_status", "newer_quote", "newer_status", "same_product"]}


def ask(allergen, old, new):
    body = {"model": MODEL, "stream": False, "think": False, "format": SCHEMA, "keep_alive": "10m",
            "options": {"temperature": 0, "seed": 0, "num_ctx": 4096, "num_thread": 6, "num_predict": 200},
            "messages": [{"role": "user", "content": PROMPT.format(allergen=allergen, old=old, new=new)}]}
    req = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(json.load(r)["message"]["content"])


def is_real(a):
    return a["newer_status"] == "ingredient" and a["older_status"] in ("absent", "warning_only") and a["same_product"]


def longer(code, imgid, text):
    """The same ingredient list, read further down the label than the flag kept."""
    return next((s for s in sections(ocr_text(code, imgid) or "", LIMIT) if s.startswith(text)), text)


def rows():
    for sample, flags, verdicts in (("first", "flags_random_v1.json", "verdicts.csv"),
                                    ("second", "flags_test2.json", "verdicts_test2.csv")):
        truth = {(r["code"], r["allergen"]): r for r in csv.DictReader(open(ROOT / verdicts, encoding="utf-8"))}
        for f in json.loads((DATA / flags).read_text(encoding="utf-8")):
            t = truth[f["code"], f["allergen"]]
            yield {"id": f"{sample}|{f['code']}|{f['allergen']}", "sample": sample, "code": f["code"],
                   "allergen": f["allergen"], "real": t["verdict"] == "real", "reason": t["reason"],
                   "old": longer(f["code"], f["old"], f["old_text"]), "new": longer(f["code"], f["new"], f["new_text"])}


def score(done):
    data = [r for r in rows() if r["id"] in done]
    for sample in ("first", "second", "both"):
        d = [r for r in data if sample in (r["sample"], "both")]
        real = {(r["sample"], r["code"]) for r in d if r["real"]}
        flagged = {(r["sample"], r["code"]) for r in d}
        kept = {(r["sample"], r["code"]) for r in d if is_real(done[r["id"]])}
        # a product counts as found only if one of its real rows was kept
        found = {(r["sample"], r["code"]) for r in d if r["real"] and is_real(done[r["id"]])}
        print(f"{sample}: {len(d)} rows, {len(flagged)} products, {len(real)} real -> kept {len(kept)}, "
              f"real found {len(found)}/{len(real)}, precision {len(found)}/{len(kept)}")
    for r in data:
        if is_real(done[r["id"]]) != r["real"]:
            print("  WRONG", r["id"], "truth", "real" if r["real"] else "false", r["reason"], done[r["id"]])


if __name__ == "__main__":
    done = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    if "--smoke" in sys.argv:
        t = time.time()
        a = ask("milk", "ingredients: rice flour, sugar, sunflower oil, salt, vanilla. may contain milk.",
                "ingredients: rice flour, sugar, palm oil, whey powder, salt, vanilla.")
        print(a, "real" if is_real(a) else "not real", f"{time.time() - t:.0f}s")
    elif "--score" in sys.argv:
        score(done)
    else:
        for n, r in enumerate(rows(), 1):
            if r["id"] in done:
                continue
            t = time.time()
            try:
                done[r["id"]] = ask(r["allergen"], r["old"], r["new"])
            except (OSError, ValueError) as e:
                print(n, r["id"], "failed", e, flush=True)
                continue
            OUT.write_text(json.dumps(done, indent=1, ensure_ascii=False), encoding="utf-8")
            print(n, r["id"], f"{time.time() - t:.0f}s", flush=True)
