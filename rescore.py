"""Compare the current reader's flags on the first sample with the hand verdicts."""
import csv
import json

old = {(r["code"], r["allergen"]): r for r in csv.DictReader(open("verdicts.csv", encoding="utf-8"))}
new = {(f["code"], f["allergen"]): f for f in json.load(open("data/flags_random.json", encoding="utf-8"))}
print("real kept", sum(k in new for k, r in old.items() if r["verdict"] == "real"), "of",
      sum(r["verdict"] == "real" for r in old.values()))
for k, r in old.items():
    if r["verdict"] == "real" and k not in new:
        print("  LOST", k)
    if r["verdict"] == "false" and k in new:
        print("  still false", k, r["reason"])
for k in sorted(set(new) - set(old)):
    f = new[k]
    print("  NEW FLAG", k, f["kind"])
    print("   OLD", f["old_text"][:400])
    print("   NEW", f["new_text"][:400])
