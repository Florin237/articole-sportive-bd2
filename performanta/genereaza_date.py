"""Etapa 4: generează o bază mare de test pentru măsurătorile de performanță.

Datele demonstrative au doar câteva rânduri, iar la atât de puține rânduri orice interogare
e instantanee, cu sau fără indecși. Scriptul creează o bază separată, cu zeci de mii de articole
și sute de mii de comentarii, ca diferența să se poată măsura.

Rulare (din folderul proiectului):
    python performanta/genereaza_date.py
    python performanta/genereaza_date.py --articole 50000 --comentarii 500000

Baza obișnuită a site-ului (data/sport_articles.sqlite3) nu este atinsă.
Toate conturile generate au parola: parola123  (ex. test1@perf.local)
"""

from __future__ import annotations

import argparse
import random
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app  # noqa: E402
import fixtures  # noqa: E402

DEFAULT_DB = ROOT / "data" / "performanta.sqlite3"
PAROLA_TEST = "parola123"

CUVINTE = ("meci gol echipa antrenor campionat finala set turneu cos minut pauza tribuna suporteri "
           "transfer lot victorie egal infrangere atac aparare portar serviciu break dribling "
           "clasament etapa derby sezon record medalie partie schi patinaj juniori nationala").split()


def fraza(rng: random.Random, n: int) -> str:
    return " ".join(rng.choice(CUVINTE) for _ in range(n)).capitalize() + "."


def main() -> None:
    parser = argparse.ArgumentParser(description="Generează baza mare pentru testele de performanță")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="fișierul creat (implicit data/performanta.sqlite3)")
    parser.add_argument("--utilizatori", type=int, default=2_000)
    parser.add_argument("--articole", type=int, default=20_000)
    parser.add_argument("--comentarii", type=int, default=200_000)
    parser.add_argument("--reactii", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=2026, help="aceeași valoare dă aceleași date")
    args = parser.parse_args()

    db = Path(args.db).resolve()
    db.parent.mkdir(parents=True, exist_ok=True)
    for f in (db, Path(str(db) + "-wal"), Path(str(db) + "-shm")):
        if f.exists():
            f.unlink()

    rng = random.Random(args.seed)
    start = time.perf_counter()
    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
    fixtures.load_fixtures(conn, app.hash_password, app.unique_slug)

    # Un singur hash PBKDF2 pentru toate conturile de test (calculul unui hash durează intenționat ~0,1 s).
    parola_hash = app.hash_password(PAROLA_TEST)
    roluri = {r["name"]: r["role_id"] for r in conn.execute("SELECT role_id, name FROM roles")}

    print("Utilizatori...")
    conn.executemany(
        "INSERT INTO users(role_id, display_name, email, password_hash) VALUES (?, ?, ?, ?)",
        [(roluri["editor"] if i % 50 == 0 else roluri["cititor"], "Test {}".format(i), "test{}@perf.local".format(i), parola_hash)
         for i in range(1, args.utilizatori + 1)])
    useri = [r[0] for r in conn.execute("SELECT user_id FROM users")]
    autori = [r[0] for r in conn.execute("SELECT u.user_id FROM users u JOIN roles r ON r.role_id=u.role_id WHERE r.name IN ('administrator','editor')")]
    categorii = [r[0] for r in conn.execute("SELECT category_id FROM categories")]
    etichete = [r[0] for r in conn.execute("SELECT tag_id FROM tags")]

    print("Articole...")
    acum = datetime(2026, 12, 1, tzinfo=timezone.utc)
    articole = []
    for i in range(args.articole):
        creat = acum - timedelta(minutes=rng.randint(0, 3 * 365 * 24 * 60))
        publicat = rng.random() < 0.9
        articole.append((rng.choice(autori), rng.choice(categorii), "Articol de test {}: {}".format(i, fraza(rng, 5)),
                         "articol-test-{}".format(i), fraza(rng, 15), " ".join(fraza(rng, 12) for _ in range(8)),
                         "published" if publicat else "draft", creat.isoformat(timespec="seconds"),
                         (creat + timedelta(hours=1)).isoformat(timespec="seconds") if publicat else None))
    conn.executemany("""INSERT INTO articles(author_id, category_id, title, slug, summary, content, status, created_at, published_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""", articole)
    ids_articole = [r[0] for r in conn.execute("SELECT article_id FROM articles")]
    conn.executemany("INSERT OR IGNORE INTO article_tags(article_id, tag_id) VALUES (?, ?)",
                     [(a, t) for a in ids_articole for t in rng.sample(etichete, rng.randint(0, 3))])

    print("Comentarii...")
    conn.executemany("INSERT INTO comments(article_id, user_id, body, status, created_at) VALUES (?, ?, ?, ?, ?)",
                     ((rng.choice(ids_articole), rng.choice(useri), fraza(rng, 10), "visible" if rng.random() < 0.95 else "hidden",
                       (acum - timedelta(minutes=rng.randint(0, 3 * 365 * 24 * 60))).isoformat(timespec="seconds"))
                      for _ in range(args.comentarii)))

    print("Reacții...")
    conn.executemany("INSERT OR IGNORE INTO reactions(article_id, user_id, kind) VALUES (?, ?, ?)",
                     ((rng.choice(ids_articole), rng.choice(useri), rng.choice(("like", "applause", "fire")))
                      for _ in range(args.reactii)))
    conn.commit()
    conn.execute("ANALYZE")
    conn.commit()
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    print("\nBaza de test a fost creată: {}".format(db))
    for t in ("users", "articles", "article_tags", "comments", "reactions"):
        print("  {:<13} {:>9,} rânduri".format(t, conn.execute("SELECT COUNT(*) FROM " + t).fetchone()[0]))
    print("  mărime fișier: {:.1f} MB, durată: {:.1f} s".format(db.stat().st_size / 1e6, time.perf_counter() - start))
    print("Conturi de test: test1@perf.local ... test{}@perf.local, parola {}".format(args.utilizatori, PAROLA_TEST))
    conn.close()


if __name__ == "__main__":
    main()
