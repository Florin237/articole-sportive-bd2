"""Etapa 4: măsoară interogările site-ului FĂRĂ și CU indecșii de performanță.

Pentru fiecare interogare importantă din app.py scriptul:
  1. afișează planul de execuție (EXPLAIN QUERY PLAN): SCAN = citește tot tabelul,
     SEARCH ... USING INDEX = sare direct la rândurile căutate;
  2. o rulează de mai multe ori și păstrează timpul median.

Rulare (după python performanta/genereaza_date.py):
    python performanta/test_indecsi.py
Rezultatele se scriu și în performanta/rezultate-indecsi.md.
Lucrează pe o copie temporară, deci baza de test nu se modifică.
"""

from __future__ import annotations

import argparse
import shutil
import sqlite3
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import List, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app  # noqa: E402

DEFAULT_DB = ROOT / "data" / "performanta.sqlite3"
REPORT = Path(__file__).resolve().parent / "rezultate-indecsi.md"

# Aceleași interogări pe care le rulează app.py (article_rows, get_article, list_users, list_categories, auth).
LISTA = """SELECT a.article_id, a.title, a.summary, c.name AS category, u.display_name AS author,
       (SELECT COUNT(*) FROM comments cm WHERE cm.article_id=a.article_id AND cm.status='visible') AS comment_count,
       (SELECT COUNT(*) FROM reactions r WHERE r.article_id=a.article_id) AS reaction_count,
       COALESCE((SELECT GROUP_CONCAT(t.name, '||') FROM article_tags at JOIN tags t ON t.tag_id=at.tag_id
                 WHERE at.article_id=a.article_id), '') AS tags
FROM articles a JOIN categories c ON c.category_id=a.category_id JOIN users u ON u.user_id=a.author_id
WHERE a.status = 'published'{} ORDER BY COALESCE(a.published_at, a.created_at) DESC LIMIT 50"""

INTEROGARI: List[Tuple[str, str, str, Sequence[object]]] = [
    ("lista", "Pagina principală: ultimele 50 de articole publicate, cu nr. de comentarii și reacții",
     LISTA.format(""), ()),
    ("categorie", "Filtru pe categorie: ultimele 50 de articole din «Tenis»",
     LISTA.format(" AND a.category_id = ?"), (2,)),
    ("comentarii", "Pagina articolului: comentariile vizibile, cele mai noi primele",
     """SELECT cm.comment_id, cm.body, cm.created_at, u.display_name AS author
        FROM comments cm JOIN users u ON u.user_id=cm.user_id
        WHERE cm.article_id=? AND cm.status='visible' ORDER BY cm.created_at DESC""", (1234,)),
    ("utilizatori", "Utilizatori și roluri: fiecare cont cu numărul de articole și comentarii",
     """SELECT u.user_id, u.display_name, r.name AS role,
               (SELECT COUNT(*) FROM articles a WHERE a.author_id=u.user_id) AS article_count,
               (SELECT COUNT(*) FROM comments c WHERE c.user_id=u.user_id) AS comment_count
        FROM users u JOIN roles r ON r.role_id=u.role_id ORDER BY r.role_id, u.display_name""", ()),
    ("categorii", "Categorii, fiecare cu numărul de articole",
     """SELECT c.category_id, c.name, COUNT(a.article_id) AS article_count
        FROM categories c LEFT JOIN articles a ON a.category_id=c.category_id
        GROUP BY c.category_id ORDER BY c.name""", ()),
    ("sesiune", "Verificarea sesiunii la fiecare cerere (cheie primară, avea deja index)",
     """SELECT u.user_id, u.display_name, r.name AS role
        FROM sessions s JOIN users u ON u.user_id=s.user_id JOIN roles r ON r.role_id=u.role_id
        WHERE s.session_id=? AND s.expires_at>? AND u.is_active=1""", ("abc", "2026-01-01")),
    ("cautare", "Căutare după un cuvânt frecvent («finala»), primele 50 de rezultate",
     LISTA.format(" AND (a.title LIKE ? OR a.summary LIKE ? OR a.content LIKE ?)"), ("%finala%",) * 3),
    ("cautare_rara", "Căutare după un cuvânt care nu apare («handbal»): LIKE '%...%' tot citește toate articolele",
     LISTA.format(" AND (a.title LIKE ? OR a.summary LIKE ? OR a.content LIKE ?)"), ("%handbal%",) * 3),
]


def mii(n: int) -> str:
    return "{:,}".format(n).replace(",", ".")


def zecimal(ms: float) -> str:
    return "{:,.2f}".format(ms).replace(",", " ").replace(".", ",").replace(" ", ".")


def plan(conn: sqlite3.Connection, sql: str, params: Sequence[object]) -> List[str]:
    return [row[3] for row in conn.execute("EXPLAIN QUERY PLAN " + sql, params)]


def masoara(conn: sqlite3.Connection, sql: str, params: Sequence[object], repetari: int) -> float:
    t0 = time.perf_counter()
    conn.execute(sql, params).fetchall()  # o rulare de încălzire (pune paginile în cache)
    durata = time.perf_counter() - t0
    if durata > 1:
        # interogările foarte lente se repetă mai puțin, ca testul să nu dureze zeci de minute
        repetari = 1 if durata > 5 else 3
    timpi = []
    for _ in range(repetari):
        t0 = time.perf_counter()
        conn.execute(sql, params).fetchall()
        timpi.append((time.perf_counter() - t0) * 1000)
    return statistics.median(timpi)


def ruleaza(conn: sqlite3.Connection, repetari: int) -> dict:
    rezultate = {}
    for cheie, _, sql, params in INTEROGARI:
        rezultate[cheie] = (masoara(conn, sql, params, repetari), plan(conn, sql, params))
    return rezultate


def main() -> None:
    parser = argparse.ArgumentParser(description="Compară interogările fără și cu indecși")
    parser.add_argument("--db", default=str(DEFAULT_DB))
    parser.add_argument("--repetari", type=int, default=15)
    args = parser.parse_args()
    sursa = Path(args.db)
    if not sursa.exists():
        raise SystemExit("Nu găsesc {}. Rulează întâi: python performanta/genereaza_date.py".format(sursa))

    with tempfile.TemporaryDirectory() as tmp:
        copie = Path(tmp) / "copie.sqlite3"
        src = sqlite3.connect(str(sursa))
        dst = sqlite3.connect(str(copie))
        src.backup(dst)
        src.close()
        conn = dst
        nr = {t: conn.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in ("users", "articles", "comments", "reactions")}

        indecsi = [(r[0], r[1]) for r in conn.execute(
            "SELECT name, sql FROM sqlite_master WHERE type='index' AND name LIKE 'idx\\_%' ESCAPE '\\' ORDER BY name")]
        print("Fără indecși: șterg {} indecși și rulez interogările...".format(len(indecsi)))
        app.drop_performance_indexes(conn)
        conn.execute("ANALYZE")
        fara = ruleaza(conn, args.repetari)

        print("Cu indecși: îi recreez din schema.sql și rulez din nou...")
        conn.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
        conn.execute("ANALYZE")
        cu = ruleaza(conn, args.repetari)
        conn.close()

    linii = ["# Rezultate: interogări fără și cu indecși", "",
             "Generat de `python performanta/test_indecsi.py` pe baza de test cu {} utilizatori, {} articole, "
             "{} comentarii și {} reacții. Timpul este mediana a {} rulări (mai puține rulări pentru interogările de peste o secundă).".format(
                 *[mii(nr[t]) for t in ("users", "articles", "comments", "reactions")], args.repetari), "",
             "| Interogare | Fără indecși | Cu indecși | Mai rapid de |", "|---|---:|---:|---:|"]
    print("\n{:<12} {:>14} {:>14} {:>10}".format("interogare", "fără indecși", "cu indecși", "factor"))
    for cheie, descriere, _, _ in INTEROGARI:
        a, b = fara[cheie][0], cu[cheie][0]
        factor = a / b if b > 0 else float("inf")
        print("{:<12} {:>11.2f} ms {:>11.2f} ms {:>9.1f}x".format(cheie, a, b, factor))
        text_factor = "**{:.0f}×**".format(factor) if factor >= 1.5 else ("la fel" if factor > 0.67 else "{:.1f}× (mai lent)".format(factor))
        linii.append("| {} | {} ms | {} ms | {} |".format(descriere, zecimal(a), zecimal(b), text_factor.replace(".", ",")))
    linii += ["", "## Planurile de execuție (EXPLAIN QUERY PLAN)", "",
              "`SCAN` înseamnă că SQLite citește tot tabelul. `SEARCH ... USING INDEX` înseamnă că sare direct la rândurile "
              "căutate. `USE TEMP B-TREE FOR ORDER BY` înseamnă o sortare separată, care dispare când rândurile vin deja "
              "ordonate din index.", ""]
    for cheie, descriere, _, _ in INTEROGARI:
        linii += ["### " + descriere, "", "Fără indecși:", "```"] + fara[cheie][1] + ["```", "Cu indecși:", "```"] + cu[cheie][1] + ["```", ""]
    linii += ["## Indecșii testați", "", "```sql"] + [sql + ";" for _, sql in indecsi] + ["```", ""]
    REPORT.write_text("\n".join(linii), encoding="utf-8")
    print("\nRaportul complet, cu planurile de execuție: {}".format(REPORT.relative_to(ROOT)))


if __name__ == "__main__":
    main()
