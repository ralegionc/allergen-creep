"""Pick 1,000 random candidates (5+ scans) plus the known case, and fetch the OCR text of their photos.

For each product: the current ingredient photo(s) and every upload a year or more older.
Run with --test2 or --big for the later samples, and with --plan to see the file count without downloading.
"""
import json
import random
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb

ROOT = Path(__file__).parent
DATA = ROOT / "data"
OCR = DATA / "ocr"
BUCKET = "https://openfoodfacts-images.s3.eu-west-3.amazonaws.com/data/"
UA = "LabelHistoryProbe/0.1 (no-contact)"
YEAR = 365 * 86400
KNOWN = "7622300689124"


def folder(code):
    z = code.zfill(13)
    return f"{z[:3]}/{z[3:6]}/{z[6:9]}/{z[9:]}"


def select(picked=None):
    con = duckdb.connect()
    codes = [r[0] for r in con.execute(
        f"SELECT code FROM read_parquet('{(DATA / 'candidates.parquet').as_posix()}') WHERE scans >= 5 ORDER BY code"
    ).fetchall()]
    if picked is None:
        picked = random.Random(0).sample(codes, 1000)
        if KNOWN not in picked:
            picked.append(KNOWN)
    con.execute("CREATE TABLE want(code VARCHAR)")
    con.executemany("INSERT INTO want VALUES (?)", [(c,) for c in picked])
    rows = con.execute(
        f"SELECT code, images FROM read_parquet('{(DATA / 'food.parquet').as_posix()}') "
        "WHERE code IN (SELECT code FROM want)").fetchall()
    out = {}
    for code, images in rows:
        raw = {i["key"]: i["uploaded_t"] for i in images if i["key"].isdigit() and i["uploaded_t"]}
        current = {}
        for i in images:
            if i["key"].startswith("ingredients") and str(i["imgid"]) in raw:
                current[i["key"]] = str(i["imgid"])
        if not current:
            continue
        newest = max(raw[i] for i in current.values())
        older = sorted(k for k, t in raw.items() if newest - t >= YEAR)
        if older:
            out[code] = {"current": current, "older": older, "times": {k: raw[k] for k in [*older, *current.values()]}}
    return out


def fetch(job):
    code, imgid = job
    path = OCR / code / f"{imgid}.json.gz"
    if path.exists():
        return "cached", path.stat().st_size
    url = f"{BUCKET}{folder(code)}/{imgid}.json.gz"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
            return "ok", len(body)
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return "missing", 0
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
    return "failed", 0


def test_sample():
    """1,000 candidates that were not in the first sample."""
    con = duckdb.connect()
    codes = [r[0] for r in con.execute(
        f"SELECT code FROM read_parquet('{(DATA / 'candidates.parquet').as_posix()}') WHERE scans >= 5 ORDER BY code"
    ).fetchall()]
    used = set(json.loads((DATA / "pilot.json").read_text(encoding="utf-8")))
    picked = random.Random(1).sample([c for c in codes if c not in used], 1000)
    return select(picked)


def big_sample():
    """10,000 candidates that were in neither earlier sample."""
    codes = [r[0] for r in duckdb.connect().execute(
        f"SELECT code FROM read_parquet('{(DATA / 'candidates.parquet').as_posix()}') WHERE scans >= 5 ORDER BY code"
    ).fetchall()]
    used = {c for n in ("pilot", "test2") for c in json.loads((DATA / f"{n}.json").read_text(encoding="utf-8"))}
    return select(random.Random(2).sample([c for c in codes if c not in used], 10000))


if __name__ == "__main__":
    name = "big" if "--big" in sys.argv else "test2" if "--test2" in sys.argv else "pilot"
    second = name != "pilot"
    path = DATA / f"{name}.json"
    if name == "big" and path.exists():
        products = json.loads(path.read_text(encoding="utf-8"))
    else:
        products = {"big": big_sample, "test2": test_sample, "pilot": select}[name]()
        path.write_text(json.dumps(products), encoding="utf-8")
    jobs = [(c, i) for c, p in products.items() for i in sorted({*p["older"], *p["current"].values()})]
    # Pairs found through the API earlier: known answers, including the biscuit the product file lacks.
    pairs = [x for x in json.loads((ROOT / "probe" / "stage2.json").read_text(encoding="utf-8")) if x["result"] == "pair"]
    extra = set() if second else {(x["code"], x[k]) for x in pairs for k in ("old", "new")} - set(jobs)
    jobs += sorted(extra)
    print("products", len(products), "files", len(jobs), "of which known pairs", len(extra),
          "biscuit included", any(c == KNOWN for c, _ in jobs))
    if "--plan" in sys.argv:
        sys.exit()
    tally, size = {}, 0
    with ThreadPoolExecutor(16 if name == "big" else 8) as pool:
        for n, (status, b) in enumerate(pool.map(fetch, jobs), 1):
            tally[status] = tally.get(status, 0) + 1
            size += b
            if n % 1000 == 0:
                print(n, tally, f"{size / 1e6:.0f} MB", flush=True)
    print("done", tally, f"{size / 1e6:.1f} MB")
