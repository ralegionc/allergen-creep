"""Pantry watcher: did a product you buy gain one of your allergens?

python watcher.py --open     then use the page at http://localhost:8794

Barcodes are looked up on Open Food Facts. Your allergens stay in data/pantry/ on this computer.
"""
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import crops
import reader
from pilot_fetch import BUCKET, UA, folder
from reader import DATA, ROOT

PORT = 8794
HOME = DATA / "pantry"
HOSTS = (BUCKET, "https://images.openfoodfacts.org/images/products/")
API = "https://world.openfoodfacts.org/api/v2/product/{}?fields=code,product_name,brands,images"
GAP = 60 * 86400  # photos closer together than this are usually the same pack
PER_MINUTE = 14   # Open Food Facts allows 15 product reads a minute
NAMES = list(reader.ALLERGENS)
# The reader knows "free from sesame" but not "free of sesame". It is left as it was tested, so this is handled here.
FREE_OF = re.compile(r"free of [^.;:()]{0,60}")
lock = threading.RLock()
recent = deque()


class Problem(Exception):
    """Something the person can act on; the text is shown on the page."""


# ---------- the check ----------

def wait_turn():
    while True:
        with lock:
            now = time.monotonic()
            while recent and now - recent[0] > 60:
                recent.popleft()
            if len(recent) < PER_MINUTE:
                recent.append(now)
                return
            pause = 60 - (now - recent[0])
        time.sleep(pause + 0.1)


def get(url, timeout=40):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
        return r.read()


def look_up(code):
    wait_turn()
    try:
        return json.loads(get(API.format(code))).get("product")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise Problem("Open Food Facts is busy. Try again in a minute." if e.code == 429
                      else f"Open Food Facts answered with error {e.code}. Try again later.")
    except (OSError, ValueError):
        raise Problem("Couldn't reach Open Food Facts. Check your internet connection and try again.")


def fetch_text(code, img):
    """Make sure the scanned text of one photo is on disk. False if it could not be fetched right now."""
    path = DATA / "ocr" / code / f"{img}.json.gz"
    if path.exists():
        return True
    reached = True
    for host in HOSTS:
        try:
            body = get(f"{host}{folder(code)}/{img}.json.gz")
        except urllib.error.HTTPError as e:
            reached = reached and e.code in (403, 404)
            continue
        except OSError:
            reached = False
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(f".{threading.get_ident()}.part")
        part.write_bytes(body)
        os.replace(part, path)
        return True
    return reached  # no text exists for this photo


def ingredients(text):
    """(ingredient part, warning part) of one list, without "free of ..." claims."""
    return reader.split_traces(FREE_OF.sub(" ", text))


def widen(section, wide):
    return next((w for w in wide if w.startswith(section)), section)


def compare(code, current, times, gap):
    """Same steps as reader.compare, but keeps the matched pair and lets the gap between photos be shorter.

    Returns [(old id, new id, old text, new text, {allergen: older label warned})], one per matched list.
    """
    labels = {i: (reader.sections(t), reader.sections(t, 2500)) for i in times if (t := reader.ocr_text(code, i))}
    olds = [(i, s, widen(s, labels[i][1])) for i in sorted(labels, key=lambda i: times[i]) for s in labels[i][0]]
    out, seen = [], set()
    for cur in current:
        for new in labels.get(cur, ([], []))[0]:
            match = next((o for o in olds if times[cur] - times[o[0]] >= gap and reader.same_list(o[1], new)), None)
            if not match:
                continue
            old_id, _, old = match
            new = widen(new, labels[cur][1])
            old_in, old_may = ingredients(old)
            new_in = ingredients(new)[0]
            gained = {a: a in reader.allergens(old_may) for a in sorted(reader.allergens(new_in) - reader.allergens(old_in))
                      if a not in seen and not reader.misread(a, new_in, old_in)}
            seen |= set(gained)
            out.append((old_id, cur, old, new, gained))
    return out


def longest(code, img, text=""):
    """The list to show: the matched one, unless that is only a scrap such as a footnote."""
    best = max(reader.sections(reader.ocr_text(code, img) or "", 2500), key=len)
    return text if len(text) * 2 >= len(best) else best


def check(code):
    product = look_up(code)
    now = int(time.time())
    if not product:
        return {"code": code, "found": False, "checked": now}
    real = product.get("code") or code
    if not re.fullmatch(r"\d{4,20}", real):
        raise Problem("Open Food Facts returned a barcode this app can't use.")
    images = product.get("images") or {}
    times = {k: int(v["uploaded_t"]) for k, v in images.items() if k.isdigit() and v.get("uploaded_t")}
    with ThreadPoolExecutor(12) as ex:
        missing = list(ex.map(lambda i: fetch_text(real, i), times)).count(False)
    if missing:
        raise Problem(f"{missing} of {len(times)} label photos couldn't be read just now. Try again in a minute.")
    labels = [i for i in sorted(times, key=times.get) if reader.sections(reader.ocr_text(real, i) or "")]
    out = {"code": code, "found": True, "checked": now, "photo_code": real, "name": product.get("product_name") or "Unnamed product",
           "brand": (product.get("brands") or "").split(",")[0].strip(), "labels": len(labels),
           "newest": None, "listed": {}, "warned": {}, "pairs": []}
    if not labels:
        return out
    newest = labels[-1]
    out["newest"] = times[newest]
    # One photo can miss a word (glare, a cut edge), so keep the latest photo each allergen was seen on, over all labels.
    for i in labels:
        for text in reader.sections(reader.ocr_text(real, i), 2500):
            for key, part in zip(("listed", "warned"), ingredients(text)):
                out[key].update(dict.fromkeys(reader.allergens(part), times[i]))

    chosen = {str(v.get("imgid")) for k, v in images.items() if k.startswith("ingredients")}
    current = sorted({*labels[-3:], *chosen} & set(labels), key=times.get, reverse=True)
    side = lambda i, text: {"img": i, "t": times[i], "text": text}

    def fuller(pair):
        o, n, a, b, gained = pair
        new = longest(real, n, b)
        return o, n, longest(real, o, a), new if set(gained) <= reader.allergens(ingredients(new)[0]) else b, gained

    found = compare(real, current, {i: times[i] for i in labels}, GAP)
    changed = [p for p in found if p[4]]
    out["pairs"] = [{"old": side(o, a), "new": side(n, b), "matched": True, "gained": g}
                    for o, n, a, b, g in map(fuller, changed or found[:1])]
    if not found and times[newest] - times[labels[0]] >= GAP:
        # The lists differ too much to compare by machine, which can itself mean a new recipe.
        out["pairs"] = [{"old": side(labels[0], longest(real, labels[0])), "new": side(newest, longest(real, newest)),
                         "matched": False, "gained": {}}]
    return out


# ---------- what is saved ----------

def load(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    part.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(part, path)


def pantry():
    return load(HOME / "pantry.json", {"allergens": [], "codes": [], "marks": {}})


def result(code):
    return load(HOME / "checks" / f"{code}.json", None)


def check_digit_ok(code):
    """The last digit of a barcode is worked out from the others, so most typing slips break it."""
    return sum(int(d) * (3 if n % 2 else 1) for n, d in enumerate(reversed(code))) % 10 == 0


def barcodes(text):
    """Barcodes in typed or pasted text; the spaces printed inside a barcode are allowed."""
    out = []
    for line in re.split(r"[\n,;]+", text):
        whole = re.sub(r"[ -]", "", line)
        out += [whole] if re.fullmatch(r"\d{6,14}", whole) else re.findall(r"(?<!\d)\d{6,14}(?!\d)", line)
    return list(dict.fromkeys(out))


# ---------- the page ----------

class Page(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, kind="application/json", status=200):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        """Refuse other websites that try to reach this page through the browser."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        origin = self.headers.get("Origin")
        return host in ("localhost", "127.0.0.1") and (not origin or urlparse(origin).hostname in ("localhost", "127.0.0.1"))

    def handle_safely(self, work):
        if not self.local():
            return self.send({"error": "Open this page from this computer."}, status=403)
        try:
            work()
        except Problem as e:
            self.send({"error": str(e)}, status=422)
        except (KeyError, ValueError, TypeError, IndexError):
            self.send({"error": "That request didn't make sense to the app."}, status=400)

    def do_GET(self):
        self.handle_safely(self.get)

    def do_POST(self):
        self.handle_safely(self.post)

    def get(self):
        url = urlparse(self.path)
        if url.path == "/":
            return self.send((ROOT / "watcher.html").read_bytes(), "text/html; charset=utf-8")
        if url.path == "/api/pantry":
            with lock:
                return self.send(self.state())
        if url.path == "/label":
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            return self.label(self.code(q), int(q["pair"]), q["side"], [a for a in NAMES if a in q.get("allergens", "").split(",")])
        self.send({"error": "Not found"}, status=404)

    def code(self, q):
        code = q["code"]
        if not re.fullmatch(r"\d{6,14}", code):
            raise ValueError
        return code

    def state(self):
        p = pantry()
        return {"allergens": p["allergens"], "names": NAMES, "marks": p["marks"],
                "items": [{"code": c, "typo": not check_digit_ok(c), "result": result(c)} for c in p["codes"]]}

    def label(self, code, n, side, allergens):
        if side not in ("old", "new"):
            raise ValueError
        r = result(code) or {}
        s = r["pairs"][n][side]
        out = HOME / "labels" / f"{code}_{s['img']}_{side}_{r['checked']}_{'-'.join(str(NAMES.index(a)) for a in allergens)}.png"
        if not out.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
            hits = set().union(*(crops.hits_for(a, FREE_OF.sub(" ", s["text"])) for a in allergens))
            part = out.with_name(f"{threading.get_ident()}_{out.name}")
            try:
                crops.crop(r["photo_code"], s["img"], s["text"], hits, part, HOSTS)
            except (OSError, ValueError, ArithmeticError):  # unreadable photo, or no way to cut the list out
                return self.send({"error": "This photo couldn't be shown."}, status=404)
            os.replace(part, out)
        self.send(out.read_bytes(), "image/png")

    def post(self):
        if (self.headers.get("Content-Type") or "").split(";")[0] != "application/json":
            raise ValueError
        q = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 100_000)))
        path = urlparse(self.path).path
        if path == "/api/check":
            code = self.code(q)
            r = check(code)
            with lock:
                if code in pantry()["codes"]:
                    save(HOME / "checks" / f"{code}.json", r)
            return self.send({"code": code, "typo": not check_digit_ok(code), "result": r})
        with lock:
            p = pantry()
            if path == "/api/allergens":
                p["allergens"] = [a for a in NAMES if a in q["allergens"]]
            elif path == "/api/add":
                codes = barcodes(q["text"])
                if not codes:
                    raise Problem("No barcode found there. Type the digits printed under the bars, one product per line.")
                p["codes"] = [c for c in codes if c not in p["codes"]] + p["codes"]
            elif path == "/api/remove":
                code = self.code(q)
                p["codes"] = [c for c in p["codes"] if c != code]
                p["marks"] = {k: v for k, v in p["marks"].items() if not k.startswith(code + ":")}
                (HOME / "checks" / f"{code}.json").unlink(missing_ok=True)
            elif path == "/api/mark":
                about = f"{self.code(q)}:{NAMES[NAMES.index(q['allergen'])]}:"
                p["marks"] = {k: v for k, v in p["marks"].items() if not k.startswith(about)}
                if q["mark"] in ("real", "false"):
                    p["marks"][f"{about}{int(q['old'])}:{int(q['new'])}"] = q["mark"]
            else:
                return self.send({"error": "Not found"}, status=404)
            save(HOME / "pantry.json", p)
            self.send(self.state())


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Page)
    print(f"Pantry watcher is at http://localhost:{PORT}  (Ctrl+C stops it)", flush=True)
    if "--open" in sys.argv:
        webbrowser.open(f"http://localhost:{PORT}")
    server.serve_forever()
