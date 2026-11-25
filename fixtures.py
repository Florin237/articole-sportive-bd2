"""Datele demonstrative (fixtures) încărcate la prima pornire a aplicației.

Parolele conturilor demo sunt salvate în baza de date doar ca hash PBKDF2.
"""

from __future__ import annotations

import sqlite3
from typing import Callable

ROLES = [
    ("administrator", "Gestionează utilizatorii, rolurile și întregul conținut."),
    ("editor", "Scrie și gestionează propriile articole, categoriile și moderează comentariile."),
    ("cititor", "Citește articole, comentează și reacționează."),
]

# (rol, nume afișat, email, parolă demo)
USERS = [
    ("administrator", "Mara Ionescu", "admin@demo.local", "admin123"),
    ("editor", "Andrei Popa", "editor@demo.local", "editor123"),
    ("cititor", "Alex Dima", "cititor1@demo.local", "cititor123"),
    ("cititor", "Ioana Radu", "cititor2@demo.local", "cititor123"),
]

DEMO_PASSWORDS = {email: password for _, _, email, password in USERS}

CATEGORIES = [
    ("Fotbal", "Campionate, echipe și analiză de joc."),
    ("Tenis", "Turnee, sportivi și rezultate importante."),
    ("Baschet", "Meciuri, echipe și povești din baschet."),
    ("Sporturi de iarnă", "Schi, patinaj și competiții de iarnă."),
]

TAGS = ["Liga 1", "analiză", "interviu", "națională", "tenis", "baschet"]

# (email autor, titlu, categorie, rezumat, conținut, stare, publicat la, etichete)
ARTICLES = [
    ("admin@demo.local", "Derby-ul etapei, văzut din mijlocul terenului", "Fotbal",
     "Un meci cu ritm, dueluri intense și câteva momente care au schimbat partida.",
     "Presiunea s-a simțit din primul fluier. Echipa gazdă a început agresiv, dar apărarea adversă a rămas compactă. După pauză, schimbările au mutat jocul spre flancuri și au deschis spații pentru ocaziile decisive.",
     "published", "2026-11-22T18:30:00+00:00", ["Liga 1", "analiză"]),
    ("admin@demo.local", "Ce ne spune jocul echipei naționale", "Fotbal",
     "O privire atentă la organizarea fără minge și la tranzițiile rapide.",
     "În ultimele partide, echipa a arătat o organizare mai bună în blocul median. Următorul pas este să transforme recuperările în ocazii clare, fără să piardă echilibrul defensiv.",
     "published", "2026-11-21T09:15:00+00:00", ["analiză", "națională"]),
    ("editor@demo.local", "Finala care a ținut tribunele în picioare", "Tenis",
     "Schimburi lungi, răsturnări de scor și un final decis după un tie-break tensionat.",
     "Finala a fost construită din răbdare. Ambii jucători au salvat mingi de break, iar serviciul a făcut diferența în momentele-cheie. Publicul a răsplătit fiecare schimb cu aplauze.",
     "published", "2026-11-20T20:10:00+00:00", ["interviu", "tenis"]),
    ("editor@demo.local", "Baschetul local crește de la o sală la alta", "Baschet",
     "Cluburile investesc în juniori și atrag tot mai mulți copii către sport.",
     "Antrenorii spun că interesul pornește de la antrenamente accesibile și continuitate. În weekend, mai multe grupe de juniori au jucat în fața unor tribune pline de părinți și colegi.",
     "published", "2026-11-19T11:00:00+00:00", ["interviu", "baschet"]),
    ("editor@demo.local", "Pregătirea pentru sezonul de iarnă", "Sporturi de iarnă",
     "Sportivii au început pregătirea pe zăpadă înaintea primelor competiții.",
     "Echipa tehnică a programat sesiuni progresive, cu accent pe siguranță și adaptarea la condițiile de pe pârtie. Primele concursuri vor arăta unde mai este nevoie de lucru.",
     "draft", None, ["analiză"]),
    ("editor@demo.local", "Trei detalii tactice care au decis meciul", "Fotbal",
     "Poziționarea fundașilor laterali a schimbat felul în care s-a construit atacul.",
     "În această analiză urmărim distanțele dintre linii, pressingul după pierderea mingii și felul în care echipa a folosit superioritatea numerică pe partea dreaptă.",
     "draft", None, ["Liga 1", "analiză"]),
]

# (index articol, email autor, text, data)
COMMENTS = [
    (0, "cititor1@demo.local", "Mi-a plăcut cum s-a schimbat ritmul după pauză.", "2026-11-22T19:05:00+00:00"),
    (0, "cititor2@demo.local", "Analiza explică foarte bine duelurile de la mijloc.", "2026-11-22T19:22:00+00:00"),
    (2, "cititor1@demo.local", "Un final excelent, tie-break-ul a fost incredibil.", "2026-11-21T08:40:00+00:00"),
    (3, "cititor2@demo.local", "E grozav să vedem atât de mulți juniori la sală.", "2026-11-20T12:10:00+00:00"),
]

# (index articol, email, tip)
REACTIONS = [
    (0, "cititor1@demo.local", "like"),
    (0, "cititor2@demo.local", "applause"),
    (1, "cititor1@demo.local", "like"),
    (2, "cititor2@demo.local", "fire"),
    (3, "cititor1@demo.local", "like"),
]


def load_fixtures(conn: sqlite3.Connection, hash_password: Callable[[str], str], slug_for: Callable[[sqlite3.Connection, str], str]) -> None:
    conn.executemany("INSERT INTO roles(name, description) VALUES (?, ?)", ROLES)
    role_ids = {r[0]: r[1] for r in conn.execute("SELECT name, role_id FROM roles")}
    for role, name, email, password in USERS:
        conn.execute(
            "INSERT INTO users(role_id, display_name, email, password_hash) VALUES (?, ?, ?, ?)",
            (role_ids[role], name, email, hash_password(password)),
        )
    user_ids = {r[0]: r[1] for r in conn.execute("SELECT email, user_id FROM users")}
    conn.executemany("INSERT INTO categories(name, description) VALUES (?, ?)", CATEGORIES)
    category_ids = {r[0]: r[1] for r in conn.execute("SELECT name, category_id FROM categories")}
    conn.executemany("INSERT INTO tags(name) VALUES (?)", [(t,) for t in TAGS])
    tag_ids = {r[0]: r[1] for r in conn.execute("SELECT name, tag_id FROM tags")}

    article_ids = []
    for email, title, category, summary, content, status, published, tags in ARTICLES:
        cur = conn.execute(
            "INSERT INTO articles(author_id, category_id, title, slug, summary, content, status, published_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (user_ids[email], category_ids[category], title, slug_for(conn, title), summary, content, status, published),
        )
        article_ids.append(cur.lastrowid)
        conn.executemany(
            "INSERT INTO article_tags(article_id, tag_id) VALUES (?, ?)",
            [(cur.lastrowid, tag_ids[t]) for t in tags],
        )
    conn.executemany(
        "INSERT INTO comments(article_id, user_id, body, created_at) VALUES (?, ?, ?, ?)",
        [(article_ids[i], user_ids[e], body, when) for i, e, body, when in COMMENTS],
    )
    conn.executemany(
        "INSERT INTO reactions(article_id, user_id, kind) VALUES (?, ?, ?)",
        [(article_ids[i], user_ids[e], kind) for i, e, kind in REACTIONS],
    )
