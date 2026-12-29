# 10,000 more products

Written before the products were picked or their text downloaded.

- Reader: version 3, sha256 starts `4d0b5664a7035582`. No edits until every flag is judged. Changes from version 2: the newer list is
  read to 2,500 characters instead of 900, compound words (Magermilch, wheatflour, Eigelb) are known, and "potrebbe
  contenere" and "free from" are understood. On the 2,000 earlier products it keeps every confirmed change, also finds
  the one missed in `TEST5.md`, and flags 26 products of which 13 are real. That is tuning, not evidence.
- Sample: 10,000 random candidates scanned by 5+ users, none from the first two samples (seed 2).
- Real has the meaning in `TEST2.md`: the newer ingredient list has an allergen the older one did not list as an
  ingredient. Every flag is judged from both label photos. A flag that cannot be settled counts as not real and is
  reported as unclear.
- Two products sharing one barcode (different food or flavour) are counted false and listed separately.
- **Main result: real products per comparable product, with a 95% interval**, from this sample alone.
- Also reported: which allergens, whether the older label already carried a warning, and the time between the photos.
  Changes that look like new labelling of an old recipe are marked.
- There is no pass mark. This measures the rate; it does not test the reader.

## Result (2026-12-25)

Reader hash checked before and after judging: unchanged. 10,000 products, 3,589 comparable, 179 flagged (241 flag rows).
Every flag was judged from both label photos. Verdicts: `verdicts_big.csv`; numbers: `score_big.py`.

**Main result: 48 of 3,589 comparable products gained an allergen as an ingredient, 1.34% (95% interval 1.01 to 1.77%).**

- In 12 of the 48, the older label had a vaguer name for what may be the same ingredient ("lecithin", "flavourings").
  Without them: 36, or 1.00% (0.73 to 1.39%).
- 3 more are unclear (older label cut off or folded) and count as not real. With them: 51, or 1.42%.
- 4 products were multipacks or different flavours under one barcode, counted false.
- Only 48 of 179 flags were real (27%). False ones: 71 already listed the allergen, 38 were warnings only,
  8 word traps, 7 "free from" claims.
- Allergens in the 48 (one product gained three): soy 23, wheat or other gluten cereals 8, milk 5, egg 4, sulphites 3,
  sesame 2, mustard 2, peanut 1, celery 1, tree nuts 1.
- Older label already warned of that allergen: 23 yes, 22 no, 3 not shown in the photo.
- Years between the photos: median 4.7, range 1.3 to 11.2. The change happened at some point in between.

Noticed afterwards, not planned: in 11 of the 48 the change was sunflower lecithin becoming soy lecithin. Changes in the
other direction were not counted, so this does not show a trend.

Judgement calls:
- Oat flour in a drink powder labelled gluten free (7613036352734) counts as real, because oats are a listed allergen.
- Soybean oil counts as soy. So 8076809580670 is real, and 18919936, which gained soy flour, is not: its older label
  already listed soybean oil.

Limits:
- This counts only what the reader flags, so the true rate is probably somewhat higher. `TEST5.md` found 1 miss in 200
  unflagged products with reader version 2. Version 3 catches that one, but its own misses have not been measured.
- One judge, an AI model, read all the photos. No second person has checked them.
- Only 36% of the products could be compared, and all were scanned by 5 or more users, so this is not a rate for all food.
