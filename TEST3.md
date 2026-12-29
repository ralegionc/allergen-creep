# Language model as second check

Written before the model saw any of the judged flags.

- Model: qwen3.5:9b through Ollama, on this PC, text only, temperature 0. Prompt and rule in `judge.py`.
- Data: the 50 hand-judged flag rows from both samples (44 products, 12 of them real).
- A flag is kept if the model says the allergen is an ingredient on the newer label, is absent or only a warning
  on the older one, and both labels are the same product.
- **Pass: at least 11 of the 12 real products kept, and at least 70% of kept products real.**
  Without the model, 12 of 44 are real (27%).
- One run, no prompt changes after seeing results. Any changed prompt needs new labelled flags.
- Limits: the prompt was written by someone who had seen these mistakes, so a pass still needs a fresh sample.
  The 18 false products in the first sample were judged from scanned text, not photos.
- Before the run, two invented-example checks led to one wording fix (a changed recipe is still the same product).

## Result (2026-12-25): FAIL

Kept 9 of 44 products; 7 of the 12 real ones (needed 11). 7 of 9 kept were real (78%, needed 70%).
- 3 misses (shrimp, foie gras, miso soup): the model credited the older label with words found only on the newer one.
- 1 miss (tinned mackerel): it treated wine as sulphites on both labels, which is arguable.
- 2 misses (cake/milk row, cookies/soy) were plain reading errors; the cake was still kept through its soy row.
- 2 wrong keeps: a Portuguese may-contain line, and the muesli whose old label is hidden by glare.
- 50 flags took 45 minutes, 50 s each.
- Next idea: ask about one label at a time, so it cannot mix them up, and reject quotes not on that label.
  By the rule above this needs newly judged flags.
