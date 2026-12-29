"""Count products whose label history could be compared, over the full Open Food Facts product file.

"Candidate" is an upper bound: the current ingredient photo has a numbered upload at least a year older.
That older upload may not show the ingredient list; only reading its text can tell.
"""
from pathlib import Path

import duckdb

ROOT = Path(__file__).parent
DATA = ROOT / "data"
SRC = (DATA / "food.parquet").as_posix()

con = duckdb.connect()
con.execute(f"SET temp_directory='{(DATA / 'tmp').as_posix()}'")
con.execute("SET memory_limit='6GB'")
con.execute("SET preserve_insertion_order=false")

con.execute(f"""
CREATE TABLE p AS
WITH x AS (
  SELECT code, unique_scans_n AS scans, countries_tags AS countries,
    [{{'id': i.key, 't': i.uploaded_t}} FOR i IN images
        IF regexp_full_match(i.key, '[0-9]+') AND i.uploaded_t IS NOT NULL] AS raw,
    [CAST(i.imgid AS VARCHAR) FOR i IN images
        IF starts_with(i.key, 'ingredients') AND i.imgid IS NOT NULL] AS ing
  FROM read_parquet('{SRC}')
),
y AS (
  SELECT *, list_max([r.t FOR r IN raw IF list_contains(ing, r.id)]) AS newest FROM x
)
SELECT code, scans, countries,
  newest IS NOT NULL AS photo,
  COALESCE(len([r FOR r IN raw IF newest - r.t >= 365 * 86400]), 0) AS older
FROM y
""")


def row(label, where):
    n, photo, cand, older = con.execute(f"""
        SELECT count(*), count(*) FILTER (photo), count(*) FILTER (older > 0),
               COALESCE(sum(older), 0)
        FROM p WHERE {where}""").fetchone()
    print(f"{label:<28}{n:>12,}{photo:>12,}{cand:>12,}{older:>14,}")


print(f"{'group':<28}{'products':>12}{'ing photo':>12}{'candidates':>12}{'older photos':>14}")
row("all", "true")
for name, tag in (("united states", "en:united-states"), ("france", "en:france"), ("canada", "en:canada")):
    row(name, f"list_contains(countries, '{tag}')")
for k in (1, 5, 20, 50):
    row(f"scanned by {k}+ users", f"scans >= {k}")

con.execute(f"COPY (SELECT code, scans, countries, older FROM p WHERE older > 0) "
            f"TO '{(DATA / 'candidates.parquet').as_posix()}' (FORMAT parquet)")
