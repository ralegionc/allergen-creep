"""Feasibility probe: pull popular products with their photo records from Open Food Facts.

Stays well under the published limits (search 10/min). Responses are cached on disk.
"""
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

UA = "LabelHistoryProbe/0.1 (no-contact)"
CACHE = Path(__file__).parent / "cache"
CACHE.mkdir(exist_ok=True)


def get(url, name, gap):
    path = CACHE / name
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    for attempt in range(5):
        time.sleep(gap * (attempt + 1))
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=90) as r:
                data = json.load(r)
            path.write_text(json.dumps(data), encoding="utf-8")
            return data
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500:
                raise
            print(name, "http", e.code, "retrying", flush=True)
        except (urllib.error.URLError, TimeoutError) as e:
            print(name, e, "retrying", flush=True)
    print(name, "gave up", flush=True)
    return None


if __name__ == "__main__":
    for country in ("united-states", "france"):
        for page in (1, 2, 3, 4):
            url = (
                "https://world.openfoodfacts.org/api/v2/search"
                f"?countries_tags_en={country}&sort_by=unique_scans_n&page_size=100&page={page}"
                "&fields=code,rev,created_t,images,allergens_tags"
            )
            try:
                d = get(url, f"search_{country}_{page}.json", gap=8)
            except urllib.error.HTTPError as e:
                print(country, page, "refused", e.code, flush=True)
                continue
            if d:
                print(country, page, "products", len(d.get("products", [])), "of", d.get("count"), flush=True)
