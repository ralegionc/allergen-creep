# Fresh-sample test of the label reader

Written before the test products were picked or their text downloaded.

- Frozen reader: reader.py, sha256 starts bec16cb71b8e22a6. No edits until this test is scored.
- Sample: 1,000 random candidates with 5+ scans, none from the first sample (seed 1).
- Every flag is judged from both label photos. Real = the newer ingredient list has an allergen the older
  one did not list as an ingredient.
- **Pass: at least half of flagged products are real.** (First version: 6 of 24. After tuning on that
  sample: 6 of 7, which is not evidence.)
- Also reported: comparable share (first sample 36%) and real products per comparable product
  (first sample 6/361 = 1.7%, about 0.8-3.6%).
- Not measured here: real changes the reader misses.

## Result (2026-12-25): FAIL

361 of 1,000 comparable, 20 flagged, **6 real** (30%, pass mark 50%). All 20 judged from both photos;
labels in `verdicts_test2.csv`.

- 06153087 (hazelnut vs apple-blueberry biscuits) meets the letter of the rule but is two flavours on one short
  barcode, so it is counted false. Counting it gives 7 of 20, still a fail.
- 3660088100282 counts as real by the rule, but wine was in both recipes: likely a label change, not a recipe change.
- The unfixed reader on the same products also flags 20, including 5 of the 6 real ones. The fixes did not generalise.
- Both samples: 12 real in 722 comparable = 1.7% (95% interval 0.95-2.9%). Missed changes are still unmeasured.
- Next idea: keep the word rules as a loose filter and add a language model that reads both lists. The 50 judged
  flags (26 + 24) can score it without new downloads.
