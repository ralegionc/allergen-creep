# Allergen Creep: data feasibility check (2026-12-24)

Question: can Open Food Facts show how often a product gains an allergen under the same barcode?

Verdict: **go**, with the limits below.

## Sample
746 of the most-scanned US (346) and French (400) products, from the search API, pages 1-4 per country.
This is biased toward popular products. Less-scanned ones will have less history.

| | US | France |
|---|---|---|
| Has an ingredient-label photo | 93% | 98% |
| Has any upload 1+ year older than it (upper bound) | 68% | 88% |

## Revision check
30 random candidates per country, up to 4 old revisions each (`?rev=N` on the product API, not in the docs pages read).

| | US | France |
|---|---|---|
| Earlier, different ingredient photo found | 18 | 29 |
| Same photo or other language | 2 | 1 |
| Not reached in 4 requests | 10 | 0 |

Median gap between the two photos: 4.7 years.

## Allergen changes among the 47 pairs
- 10 gained an OFF allergen tag.
- Only **1 was a real change**: barcode 7622300689124, a chocolate-chip biscuit. The 2018 label has milk under
  "may contain"; the 2026 label lists skimmed milk powder as an ingredient.
- 3 others checked by photo showed no allergen gain. The remaining 6 were judged from the old typed text,
  which already named the allergen (photos not viewed).
- The other 37 pairs were NOT inspected, so 1/47 is a floor on one event, not a rate.
- The US 2023 sesame known-answer check has not been run.

## How to scale (no API crawling)
- Product file: `food.parquet` (7.89 GB) from Hugging Face `openfoodfacts/product-database`; the `images`
  field keeps `uploaded_t` for every upload.
- Label text: public AWS bucket `openfoodfacts-images`, one OCR file per photo (`<folder>/<id>.json.gz`,
  about 10-14 KB). Confirmed present for both biscuit photos. Synced monthly, so some are missing.
- Find ingredient lists in OCR text, compare allergen words between dates, separating "contains" from "may contain".

## Traps
- Allergen tags are not evidence: 9 of 10 gains were data entry catching up.
- Upload date is not manufacture date.
- Anonymous search returns 401 on deep pages. API limits: 15 product reads/min, 10 searches/min.

## Full-file count (2026-12-24)
`data/food.parquet`, Hugging Face commit dea5b569, sha256 48dff2f5...b273 (verified). Script: `count_pairs.py`.
Candidate = upper bound (current ingredient photo plus any upload 1+ year older).

| Group | Products | Ingredient photo | Candidates | Older photos |
|---|---|---|---|---|
| All | 4,878,133 | 1,188,981 | 241,753 | 861,409 |
| US | 1,007,211 | 91,024 | 22,810 | 61,843 |
| France | 1,267,395 | 536,367 | 99,032 | 446,778 |
| Canada | 129,756 | 22,932 | 9,081 | 27,789 |
| Scanned by 5+ users | 124,523 | 95,391 | 46,506 | 283,510 |

Next: pilot on 1,000 random candidates scanned by 5+ users, about 7,000 OCR files (about 85 MB), with the
biscuit 7622300689124 added as a known answer. Needs his OK; not downloaded.

## Product file gap (found 2026-12-25)
374 of 746 sampled popular products (and 22 of the 47 pairs, including the biscuit) are NOT in the Hugging Face
parquet. Cause unknown. Every full-file count above is too low. The JSONL export is the likely fix (not tried).

## Label reader pilot (2026-12-25)
7,250 OCR files, 98.7 MB, 14 missing. Scripts: `pilot_fetch.py`, `reader.py`, `pilot_run.py`; labels: `verdicts.csv`.
- Known pairs: 25 of 47 comparable; only the biscuit flagged.
- Random 1,000 (5+ scans): 361 comparable, 24 products flagged, **6 real** (all confirmed by photo), 18 false
  (judged from OCR text). Precision 6/24.
- False flags (26 flag rows): 9 OCR misreads ("ceuf" for oeuf), 4 missed may-contain wording, 6 word traps.
- Real: soy/milk/sesame added in 4 products that already warned "may contain"; sulphites newly declared in 2.
- Rate 1.7% of comparable products (95% interval about 0.8-3.6%). Changes the reader missed are unknown.
- Fixing the reader on this sample is tuning; measure the fixed version on a fresh sample.

## Tests on 2026-12-25

| Test | Question | Outcome |
|---|---|---|
| `TEST2.md` | Are at least half of the fixed reader's flags real on 1,000 new products? | Failed: 6 of 20 |
| `TEST3.md` | Can a local language model filter the flags, reading both labels together? | Failed: kept 7 of 12 real |
| `TEST4.md` | The same, one label at a time | Missed the bar: kept 12 of 12 real, but only 12 of 18 kept were real (67% against 70%) |
| `TEST5.md` | How many changes does the reader miss? | 1 in 200 unflagged products |
| `TEST6.md` | What is the rate on 10,000 new products? | 48 of 3,589 comparable products, 1.3% (1.0 to 1.8%) |

**Best estimate: about 1.3% of comparable products gained an allergen as an ingredient (95% interval 1.0 to 1.8%)**.
The 48 products that changed had a median of 4.7 years between their two photos. The rate is 1.0% without the changes that may be only new labelling. This is a floor: it leaves
out what the reader misses. The earlier 2.1% (1.2 to 4.2%) came from 2,000 products and included an estimate for misses.
About half (22 of 45 where it could be seen) had no earlier warning for that allergen.
Only about 36% of the sampled products could be compared. The text reader proposed candidates and an AI model
then judged each one from both photos; 27% of the candidates survived that judgement, and the 48 above are what
survived. No person has double-checked those 48, so the AI model's own error rate is not measured.

Photo checking: `crops.py` cuts the ingredient lists out, `sheets.py` lays old and new side by side, `whole.py` shows the
full photos. The scanned text alone gave wrong calls in several cases, so photos stay the final word.

## Pantry watcher (2026-12-26)
`watcher.py` and `watcher.html`: a local page that runs the same comparison on barcodes the user enters. How to run it is in
`README.md`. `test_watcher.py` compares it with the reader on 1,679 products from the study: identical, and all 50 confirmed
changes are found. The page adds one rule of its own, ignoring "free of ..." claims, because the reader took "free of
gluten, soy, nuts and sesame" for ingredients. That rule changed no alert among the 1,679 products. `reader.py` is unchanged.
