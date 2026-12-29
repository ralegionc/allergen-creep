# Allergen Creep

How often does a food product gain an allergen while keeping the same barcode? In a check of dated label photos from
Open Food Facts, 48 of 3,589 comparable products did, or 1.3% (95% interval 1.0 to 1.8%). Changes were judged from
both photos by an AI model, and no person has double-checked them. The method and results are in [FINDINGS.md](FINDINGS.md).

## Pantry watcher

A small page that runs on your own computer. You pick your allergens and add the barcodes of what you buy. It shows
products whose label seems to have gained one of those allergens, with the older and newer label side by side.

    pip install -r requirements.txt
    python watcher.py --open

The page opens at http://localhost:8794. Press Ctrl+C in the terminal to stop it.

**It is not a safety check. Always read the pack in your hand.**

- Only about 1 alert in 4 was a real change in the 10,000-product test, so compare the two photos each time.
- "No gain found" is not proof. The scanned text can miss a word, and the newest photo can be years old.
- Many products have too few label photos to compare. In the test, about 36% could be compared.
- It can say the older label had no warning when there was one, because some warnings are printed away from the list.
- It checks only when you press a button. It does not watch in the background.

Barcodes are sent to Open Food Facts to look products up. Your allergens and verdicts stay in `data/pantry/`.

`python test_watcher.py` checks that the page's comparison agrees with the study's. That part needs the
study's data in `data/`, which is not included here, and is skipped without it.

Product data: Open Food Facts, Open Database License. Photos: Open Food Facts contributors, CC BY-SA. Code: MIT.
