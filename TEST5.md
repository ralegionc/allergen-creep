# Missed changes

Written before the 200 products were drawn.

- Population: products from both 1,000-product samples that the frozen reader (`reader.py`, sha256 `bec16cb71b8e22a6`)
  could compare and did not flag. 200 drawn at random, seed 5.
- For each, the old and new ingredient lists the reader paired are compared word by word, read further down the label
  than the reader does (1,500 characters against 900). Every added or changed word is read by hand.
- A **miss** has the same meaning as a real flag in `TEST2.md`: the newer ingredient list has an allergen that the older
  one did not list as an ingredient. Ingredients that imply an allergen without naming it (malt, semolina) count.
- Any product with a possible new allergen is settled from both photos.
- Reported: misses out of 200 with a 95% interval, and the overall rate corrected for them.
- Not covered: products the reader could not compare at all, and text the scanner never picked up.

## Result (2026-12-25)

698 products were comparable and unflagged. Of the 200 drawn, **1 is a miss** (0.5%, 95% interval 0.1 to 2.8%).

- **Miss: 3242274005658**, a chicken and bacon salad with a cookie. The cookie's emulsifier changed from sunflower
  lecithin to "lécithines (dont soja)". The older label only warned of soy traces. Confirmed on both photos (4 and 12).
  The reader stops 900 characters into a list and this word is at 970. 6 of the 200 newer lists run past 900.
- Not a miss: 3178530424300. The text suggested new milk powder, but the older photo (2) already lists it; the scanner
  lost the words under glare.
- Not a miss: 3256223371725. "(lait)" was added next to a cheese powder that was already in the list.
- 3 of the 200 are not ingredient lists at all, only sentences containing "ingredients" (3045320517620, 0011110860057,
  4088600107011).

**Overall rate.** 12 confirmed changes in 725 comparable products, plus about 3.5 missed (698 x 1/200), gives
**about 2.1%, 95% interval 1.2 to 4.2%**. On this estimate the reader finds roughly three quarters of the changes, but
one miss is too few to pin that share down.

Only the possible misses were checked on photos. The other products were judged from the scanned text, so an allergen
the scanner never picked up on the newer label would go unseen.
