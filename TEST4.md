# One label at a time

Written before this version ran on any judged flag.

- **This is tuning, not a test.** The same 50 flags already showed that the two-label version mixes the labels up.
  A good score only earns a proper test on new products.
- Same model, settings, status definitions and label text as `TEST3.md`. What changes: each label is read in its
  own request, and a script checks that the quoted words are on that label. Code in `judge_one.py`.
- A flag is dropped if the newer label does not have the allergen as an ingredient, or if the older label already
  does and the quote is really on it. Everything else is kept, including unreadable labels.
- The same-product question is gone, because it needs both labels. The two-flavour biscuit (06153087) may
  therefore be kept, and would count as a wrong keep.
- The newer label is read first. If it rules the flag out, the older one is not read, since it cannot change
  the answer.
- **Same bar: at least 11 of the 12 real products kept, and at least 70% of kept products real.**
- One run on the flags. **If it misses the bar, the model is dropped and flags are checked by hand.**

## Result (2026-12-25): MISSES THE BAR

Kept 18 of 44 products, with all 12 real ones among them (needed 11). 12 of 18 kept were real (67%, needed 70%).
By the rule above, the model is dropped and flags are checked by hand.

- Splitting the labels fixed the mix-ups: 3 of 83 labels got a quote that is not on them, against 9 of 50 flags before.
- The six wrong keeps: two scanner misspellings on the older label ("sola" for soia, "fait entier" for lait entier),
  nutmeg read as a nut, a factory allergen list, soy hidden by glare, and the two-flavour biscuit.
- One real flag row was still lost (3263850576010, milk). The product was kept through its soy row.
- 12 of 12 on flags used for tuning is weak evidence: the 95% interval for the share of real changes kept is 76 to 100%.
- 83 labels took 52 minutes.
