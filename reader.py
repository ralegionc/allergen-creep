"""Read ingredient lists out of photo OCR and flag allergens that newly appear as ingredients."""
import gzip
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
YEAR = 365 * 86400

HEADER = re.compile(r"\b(ingredients?|ingredientes|ingredienti|ingredienten|zutaten)\b")
# Where an ingredient list stops: nutrition tables, storage advice, weights.
STOP = re.compile(
    r"nutrition|valeurs? nutri|declaration nutri|nahrwert|informacion nutri|valori nutri|voedingswaarde|"
    r"a conserver|conservation|keep refrigerated|store in|poids net|net w|distributed by|best before|consommer")
MAY = re.compile(
    r"may (also )?contain|peut (aussi |egalement )?contenir|peuvent contenir|pouvant contenir|susceptible de contenir|"
    r"pode(m)? conter|kan (indeholde|inneholde|innehalla)|bevat mogelijk|moze zawierac|elabore dans un atelier|traces? (eventuelles?|possibles?|de|d')|"
    r"presence (eventuelle|possible)|kann .{0,30}(enthalten|spuren)|spuren|puede contener|trazas|"
    r"(puo|potrebbe) contenere|tracce|kan .{0,30}bevatten|sporen van|(produced|made|manufactured|processed) (in|on) |"
    r"fabrique dans un atelier|atelier qui")

# Phrases that hold an allergen word without the allergen, removed before matching.
DECOYS = re.compile(
    r"(cocoa|cacao|shea|karite|peanut|almond|cashew|apple) butter|beurre (de |d')(cacao|karite|cacahuetes?|arachide)|"
    r"(coconut|almond|soy|soya|oat|rice) (milk|cream)|(lait|creme) (de |d')(coco|amande|soja|avoine|riz)|"
    r"noix( \d+ ?%)? (de )?(coco|muscade)|yogh?urt alternative|(kokos|amandel|haver|rijst|soja)melk|"
    r"sans (ble|soja|sesame|arachides?|fruits? a coque|moutarde)|"
    r"(intolerante?s?|intolerance) (au|a la|aux) (lactose|gluten)|lactose[ -]intoleran\w+|water chestnuts?|ble noir|buckwheat|eggplants?|"
    r"free from [^.;:()]{0,60}|(gluten|lactose|milk|egg|soy|nut|dairy|wheat)[ -]free|sans (gluten|lactose|lait|oeufs?)|glutenfrei")

ALLERGENS = {
    "milk": r"(?!(?:kokos|mandel|hafer|soja|reis)milch)\w*milch\w*|\w*molke\w*|\w*melkpoeder|weipoeder|magere melk\w*|milk|lait|laits|lactose|lactoserum|whey|butter|beurre|creme|cream|cheese|fromage|casein\w*|yog[h]?urt|yaourt|butter\w*|sahne|leche|latte|melk",
    "egg": r"\w*eigelb\w*|\w*eiklar\w*|\w*vollei\w*|eggs?|oeufs?|eier|ei|huevos?|uova|uovo|eieren|albumen|albumin",
    "peanut": r"peanuts?|cacahuetes?|arachides?|erdnuss\w*|cacahuetes?|arachidi|pinda",
    "tree nuts": r"almonds?|hazelnuts?|walnuts?|cashews?|pecans?|pistachios?|amandes?|noisettes?|noix|cajou|pistaches?|mandel\w*|haselnuss\w*|walnuss\w*|almendras?|avellanas?|nocciole?|mandorle|hazelnoten|amandelen",
    "soy": r"soy|soya|soja\w*|soia",
    "wheat/gluten": r"\w*wheat\w*|gluten|barley|rye|oats?|ble|froment|orge|seigle|avoine|epeautre|weizen\w*|gerste\w*|roggen\w*|hafer\w*|dinkel\w*|trigo|cebada|avena|frumento|grano|tarwe|gerst",
    "sesame": r"sesame|sesam\w*|sesamo",
    "mustard": r"mustard|moutarde|senf\w*|mostaza|senape|mosterd",
    "celery": r"celery|celeri|sellerie|apio|sedano|selderij",
    "fish": r"fish|poisson|fisch\w*|pescado|pesce|anchov\w*|anchois|tuna|thon|salmon|saumon|cod(?![.:])|cabillaud",
    "shellfish": r"shrimps?|prawns?|crevettes?|crabe?|lobster|homard|crustac\w*|mollus\w*|mussels?|moules|oysters?|huitres?",
    "sulphites": r"sul(ph|f)ites?|sulfite|sulfit\w*|solfiti|sulfitos|metabisul(ph|f)ite|disulfite",
    "lupin": r"lupins?|lupine\w*",
}
ALLERGENS = {k: re.compile(rf"\b({v})\b") for k, v in ALLERGENS.items()}


def fold(text):
    text = text.lower().replace("œ", "oe").replace("’", "'")
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    text = re.sub(r"-\n", "", text)
    return re.sub(r"\s+", " ", text)


def ocr_text(code, imgid):
    path = DATA / "ocr" / code / f"{imgid}.json.gz"
    if not path.exists():
        return None
    try:
        d = json.load(gzip.open(path, "rt", encoding="utf-8"))
        r = (d.get("responses") or [{}])[0]
    except (OSError, ValueError, EOFError):
        return None
    full = (r.get("fullTextAnnotation") or {}).get("text")
    if not full and r.get("textAnnotations"):
        full = r["textAnnotations"][0].get("description")
    return full or ""


def sections(text, limit=900):
    """Ingredient lists in one photo's text; a multilingual pack can hold several."""
    text = fold(text)
    heads = [m.start() for m in HEADER.finditer(text)]
    out = []
    for n, start in enumerate(heads):
        end = min([start + limit] + heads[n + 1:n + 2])
        stop = STOP.search(text, start + 20, end)
        if stop:
            end = stop.start()
        if end - start >= 30:
            out.append(text[start:end])
    return out


def split_traces(section):
    """(ingredients, may-contain) text: from a may-contain marker to the end of its sentence is traces."""
    keep, traces, trailing = [], [], False
    for sentence in re.split(r"(?<=[.!])\s", section):
        m = MAY.search(sentence)
        if not m and trailing and len(sentence) < 50:
            traces.append(sentence)
            trailing = False
            continue
        trailing = bool(m)
        if m:
            keep.append(sentence[:m.start()])
            traces.append(sentence[m.start():])
        else:
            keep.append(sentence)
    return " ".join(keep), " ".join(traces)


def allergens(text):
    text = DECOYS.sub(" ", text)
    return {k for k, rx in ALLERGENS.items() if rx.search(text)}


REAL_NEIGHBOURS = {"boeuf", "neuf", "veuf"}


def one_edit(a, b):
    if a == b or abs(len(a) - len(b)) > 1:
        return a == b
    if len(a) > len(b):
        a, b = b, a
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), len(a))
    return a[i + (len(a) == len(b)):] == b[i + 1:]


def misread(allergen, new_text, old_text):
    """True if every word that raised this allergen has a one-letter-off twin in the old list."""
    hits = {m.group(0) for m in ALLERGENS[allergen].finditer(DECOYS.sub(" ", new_text))}
    old = set(re.findall(r"[a-z]+", DECOYS.sub(" ", old_text))) - REAL_NEIGHBOURS
    return bool(hits) and all(len(h) >= 4 and any(one_edit(h, w) for w in old) for h in hits)


def words(section):
    return set(re.findall(r"[a-z]{3,}", split_traces(section)[0]))


def same_list(a, b, floor=0.6):
    wa, wb = words(a), words(b)
    if min(len(wa), len(wb)) < 4:
        return False
    shared = len(wa & wb)
    return shared / len(wa) >= floor and shared / len(wb) >= floor


def compare(code, current_ids, older_ids, times):
    """Return (comparable, flags) for one product."""
    olds = []
    for i in sorted(older_ids, key=lambda i: times[i]):
        for s in sections(ocr_text(code, i) or ""):
            wide = next((w for w in sections(ocr_text(code, i), 2500) if w.startswith(s)), s)
            olds.append((i, s, wide))
    comparable, flags = False, {}
    for cur in current_ids:
        for new in sections(ocr_text(code, cur) or ""):
            match = next((o for o in olds if times[cur] - times[o[0]] >= YEAR and same_list(o[1], new)), None)
            if not match:
                continue
            comparable = True
            old_id, old, wide = match
            new_wide = next((w for w in sections(ocr_text(code, cur) or "", 2500) if w.startswith(new)), new)
            old_in, old_may = split_traces(wide)
            new_in, _ = split_traces(new_wide)
            for a in allergens(new_in) - allergens(old_in):
                if misread(a, new_in, old_in):
                    continue
                flags.setdefault(a, {
                    "code": code, "allergen": a, "old": old_id, "new": cur,
                    "kind": "was may-contain" if a in allergens(old_may) else "new",
                    "years": round((times[cur] - times[old_id]) / YEAR, 1), "old_text": wide, "new_text": new_wide})
    return comparable, list(flags.values())
