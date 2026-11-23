from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
DATA = ROOT / "data"
DB_PATH = DATA / "sport_articles.sqlite3"
SCHEMA_PATH = ROOT / "schema.sql"
HOST, PORT = "127.0.0.1", 8765


def connect_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = value.translate(str.maketrans("ăâîșț", "aais t".replace(" ", "")))
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value or "articol"


def unique_slug(conn: sqlite3.Connection, title: str, article_id: int | None = None) -> str:
    base = slugify(title)
    candidate = base
    suffix = 2
    while True:
        row = conn.execute("SELECT article_id FROM articles WHERE slug = ?", (candidate,)).fetchone()
        if row is None or (article_id is not None and row["article_id"] == article_id):
            return candidate
        candidate = f"{base}-{suffix}"
        suffix += 1


def init_db() -> None:
    DATA.mkdir(exist_ok=True)
    with connect_db() as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        if conn.execute("SELECT COUNT(*) FROM roles").fetchone()[0]:
            return
        conn.executemany(
            "INSERT INTO roles(name, description) VALUES (?, ?)",
            [
                ("administrator", "Gestionează utilizatorii și întregul conținut."),
                ("editor", "Redactează și gestionează articole."),
                ("cititor", "Citește articole și participă la discuții."),
            ],
        )
        conn.executemany(
            "INSERT INTO users(role_id, display_name, email) VALUES (?, ?, ?)",
            [
                (1, "Mara Ionescu", "admin@demo.local"),
                (2, "Andrei Popa", "editor@demo.local"),
                (3, "Alex Dima", "cititor1@demo.local"),
                (3, "Ioana Radu", "cititor2@demo.local"),
            ],
        )
        conn.executemany(
            "INSERT INTO categories(name, description) VALUES (?, ?)",
            [
                ("Fotbal", "Campionate, echipe și analiză de joc."),
                ("Tenis", "Turnee, sportivi și rezultate importante."),
                ("Baschet", "Meciuri, echipe și povești din baschet."),
                ("Sporturi de iarnă", "Schi, patinaj și competiții de iarnă."),
            ],
        )
        conn.executemany(
            "INSERT INTO tags(name) VALUES (?)",
            [(name,) for name in ["Liga 1", "analiză", "interviu", "națională", "tenis", "baschet"]],
        )
        articles = [
            (1, "Derby-ul etapei, văzut din mijlocul terenului", "Fotbal", "Un meci cu ritm, dueluri intense și câteva momente care au schimbat partida.", "Presiunea s-a simțit din primul fluier. Echipa gazdă a început agresiv, dar apărarea adversă a rămas compactă. După pauză, schimbările au mutat jocul spre flancuri și au deschis spații pentru ocaziile decisive.", "published", "2026-11-22T18:30:00+00:00", [1, 2]),
            (1, "Ce ne spune jocul echipei naționale", "Fotbal", "O privire atentă la organizarea fără minge și la tranzițiile rapide.", "În ultimele partide, echipa a arătat o organizare mai bună în blocul median. Următorul pas este să transforme recuperările în ocazii clare, fără să piardă echilibrul defensiv.", "published", "2026-11-21T09:15:00+00:00", [2, 4]),
            (2, "Finala care a ținut tribunele în picioare", "Tenis", "Schimburi lungi, răsturnări de scor și un final decis după un tie-break tensionat.", "Finala a fost construită din răbdare. Ambii jucători au salvat mingi de break, iar serviciul a făcut diferența în momentele-cheie. Publicul a răsplătit fiecare schimb cu aplauze.", "published", "2026-11-20T20:10:00+00:00", [3, 5]),
            (2, "Baschetul local crește de la o sală la alta", "Baschet", "Cluburile investesc în juniori și atrag tot mai mulți copii către sport.", "Antrenorii spun că interesul pornește de la antrenamente accesibile și continuitate. În weekend, mai multe grupe de juniori au jucat în fața unor tribune pline de părinți și colegi.", "published", "2026-11-19T11:00:00+00:00", [3, 6]),
            (2, "Pregătirea pentru sezonul de iarnă", "Sporturi de iarnă", "Sportivii au început pregătirea pe zăpadă înaintea primelor competiții.", "Echipa tehnică a programat sesiuni progresive, cu accent pe siguranță și adaptarea la condițiile de pe pârtie. Primele concursuri vor arăta unde mai este nevoie de lucru.", "draft", None, [2]),
            (2, "Trei detalii tactice care au decis meciul", "Fotbal", "Poziționarea fundașilor laterali a schimbat felul în care s-a construit atacul.", "În această analiză urmărim distanțele dintre linii, pressingul după pierderea mingii și felul în care echipa a folosit superioritatea numerică pe partea dreaptă.", "draft", None, [1, 2]),
        ]
        category_ids = {r["name"]: r["category_id"] for r in conn.execute("SELECT category_id, name FROM categories")}
        for author_id, title, category, summary, content, status, published, tag_ids in articles:
            cursor = conn.execute(
                "INSERT INTO articles(author_id, category_id, title, slug, summary, content, status, published_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (author_id, category_ids[category], title, unique_slug(conn, title), summary, content, status, published),
            )
            conn.executemany(
                "INSERT INTO article_tags(article_id, tag_id) VALUES (?, ?)",
                [(cursor.lastrowid, tag_id) for tag_id in tag_ids],
            )
        conn.executemany(
            "INSERT INTO comments(article_id, user_id, body, created_at) VALUES (?, ?, ?, ?)",
            [
                (1, 3, "Mi-a plăcut cum s-a schimbat ritmul după pauză.", "2026-11-22T19:05:00+00:00"),
                (1, 4, "Analiza explică foarte bine duelurile de la mijloc.", "2026-11-22T19:22:00+00:00"),
                (3, 3, "Un final excelent, tie-break-ul a fost incredibil.", "2026-11-21T08:40:00+00:00"),
                (4, 4, "E grozav să vedem atât de mulți juniori la sală.", "2026-11-20T12:10:00+00:00"),
            ],
        )
        conn.executemany(
            "INSERT INTO reactions(article_id, user_id, kind) VALUES (?, ?, ?)",
            [(1, 3, "like"), (1, 4, "applause"), (2, 3, "like"), (3, 4, "fire"), (4, 3, "like")],
        )


def article_rows(conn: sqlite3.Connection, query: str = "", category_id: int | None = None, include_drafts: bool = False) -> list[dict]:
    conditions: list[str] = []
    values: list[object] = []
    if not include_drafts:
        conditions.append("a.status = 'published'")
    if query:
        like = f"%{query}%"
        conditions.append("(a.title LIKE ? OR a.summary LIKE ? OR a.content LIKE ?)")
        values.extend([like, like, like])
    if category_id:
        conditions.append("a.category_id = ?")
        values.append(category_id)
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    rows = conn.execute(
        f"""SELECT a.article_id, a.title, a.slug, a.summary, a.content, a.status, a.created_at, a.published_at,
                   c.category_id, c.name AS category, u.display_name AS author,
                   (SELECT COUNT(*) FROM comments cm WHERE cm.article_id=a.article_id AND cm.status='visible') AS comment_count,
                   (SELECT COUNT(*) FROM reactions r WHERE r.article_id=a.article_id) AS reaction_count,
                   COALESCE((SELECT GROUP_CONCAT(t.name, '||') FROM article_tags at JOIN tags t ON t.tag_id=at.tag_id WHERE at.article_id=a.article_id), '') AS tags
            FROM articles a JOIN categories c ON c.category_id=a.category_id JOIN users u ON u.user_id=a.author_id
            {where} ORDER BY CASE a.status WHEN 'published' THEN 0 ELSE 1 END, COALESCE(a.published_at,a.created_at) DESC""",
        values,
    ).fetchall()
    return [dict(row) | {"tags": [t for t in row["tags"].split("||") if t]} for row in rows]


class Handler(BaseHTTPRequestHandler):
    server_version = "TribunaBD2/1.0"

    def log_message(self, _format: str, *_args: object) -> None:
        return

    def send_json(self, payload: object, status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 1_000_000:
            raise ValueError("Cererea este prea mare.")
        raw = self.rfile.read(length) if length else b"{}"
        value = json.loads(raw.decode("utf-8"))
        if not isinstance(value, dict):
            raise ValueError("Corpul cererii trebuie să fie un obiect JSON.")
        return value

    def respond_error(self, message: str, status: int = 400) -> None:
        self.send_json({"error": message}, status)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        params = parse_qs(parsed.query)
        try:
            with connect_db() as conn:
                if path == "/api/articles":
                    q = params.get("q", [""])[0].strip()[:120]
                    raw_category = params.get("category", [""])[0]
                    cat_id = int(raw_category) if raw_category.isdigit() else None
                    include_drafts = params.get("all", [""])[0] == "1"
                    return self.send_json(article_rows(conn, q, cat_id, include_drafts))
                if path == "/api/categories":
                    rows = conn.execute("""SELECT c.category_id, c.name, c.description,
                        COUNT(a.article_id) AS article_count FROM categories c
                        LEFT JOIN articles a ON a.category_id=c.category_id
                        GROUP BY c.category_id ORDER BY c.name""").fetchall()
                    return self.send_json([dict(r) for r in rows])
                if path == "/api/metrics":
                    return self.send_json({
                        "articles": conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0],
                        "categories": conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0],
                        "comments": conn.execute("SELECT COUNT(*) FROM comments").fetchone()[0],
                        "reactions": conn.execute("SELECT COUNT(*) FROM reactions").fetchone()[0],
                    })
                parts = path.strip("/").split("/")
                if len(parts) == 3 and parts[:2] == ["api", "articles"] and parts[2].isdigit():
                    article = next((a for a in article_rows(conn, include_drafts=True) if a["article_id"] == int(parts[2])), None)
                    if not article:
                        return self.respond_error("Articolul nu a fost găsit.", 404)
                    comments = conn.execute("""SELECT cm.comment_id, cm.body, cm.created_at,
                        u.display_name AS author FROM comments cm JOIN users u ON u.user_id=cm.user_id
                        WHERE cm.article_id=? AND cm.status='visible' ORDER BY cm.created_at DESC""", (int(parts[2]),)).fetchall()
                    return self.send_json({"article": article, "comments": [dict(r) for r in comments]})
            return self.serve_static(path)
        except (sqlite3.Error, ValueError, json.JSONDecodeError) as exc:
            self.respond_error(str(exc), 400)

    def do_POST(self) -> None:
        path = unquote(urlparse(self.path).path)
        try:
            data = self.read_json()
            with connect_db() as conn:
                if path == "/api/articles":
                    title = str(data.get("title", "")).strip()
                    content = str(data.get("content", "")).strip()
                    summary = str(data.get("summary", "")).strip()
                    category_id = int(data.get("category_id", 0))
                    status = data.get("status", "draft")
                    if not title or not content or not conn.execute("SELECT 1 FROM categories WHERE category_id=?", (category_id,)).fetchone():
                        return self.respond_error("Completează titlul, textul și categoria.")
                    if status not in ("draft", "published"):
                        return self.respond_error("Starea articolului nu este validă.")
                    published_at = now_iso() if status == "published" else None
                    cur = conn.execute("INSERT INTO articles(author_id,category_id,title,slug,summary,content,status,published_at) VALUES (2,?,?,?,?,?,?,?)",
                                       (category_id, title, unique_slug(conn, title), summary, content, status, published_at))
                    self.save_tags(conn, cur.lastrowid, data.get("tags", ""))
                    return self.send_json({"article_id": cur.lastrowid}, 201)
                if path == "/api/categories":
                    name = str(data.get("name", "")).strip()
                    if not name:
                        return self.respond_error("Numele categoriei este obligatoriu.")
                    cur = conn.execute("INSERT INTO categories(name,description) VALUES (?,?)", (name, str(data.get("description", "")).strip()))
                    return self.send_json({"category_id": cur.lastrowid}, 201)
                parts = path.strip("/").split("/")
                if len(parts) == 4 and parts[:2] == ["api", "articles"] and parts[2].isdigit() and parts[3] == "comments":
                    article_id = int(parts[2])
                    body = str(data.get("body", "")).strip()
                    if not body:
                        return self.respond_error("Comentariul nu poate fi gol.")
                    if not conn.execute("SELECT 1 FROM articles WHERE article_id=?", (article_id,)).fetchone():
                        return self.respond_error("Articolul nu a fost găsit.", 404)
                    cur = conn.execute("INSERT INTO comments(article_id,user_id,body) VALUES (?,3,?)", (article_id, body[:2000]))
                    return self.send_json({"comment_id": cur.lastrowid}, 201)
                if len(parts) == 4 and parts[:2] == ["api", "articles"] and parts[2].isdigit() and parts[3] == "reactions":
                    article_id = int(parts[2])
                    kind = data.get("kind", "like")
                    if kind not in ("like", "applause", "fire"):
                        return self.respond_error("Tipul reacției nu este valid.")
                    existing = conn.execute("SELECT reaction_id FROM reactions WHERE article_id=? AND user_id=3 AND kind=?", (article_id, kind)).fetchone()
                    if existing:
                        conn.execute("DELETE FROM reactions WHERE reaction_id=?", (existing["reaction_id"],))
                        return self.send_json({"active": False})
                    conn.execute("INSERT INTO reactions(article_id,user_id,kind) VALUES (?,3,?)", (article_id, kind))
                    return self.send_json({"active": True}, 201)
            self.respond_error("Ruta nu a fost găsită.", 404)
        except sqlite3.IntegrityError as exc:
            self.respond_error("Există deja o categorie cu acest nume sau datele nu respectă relațiile bazei de date.", 409)
        except (sqlite3.Error, ValueError, json.JSONDecodeError) as exc:
            self.respond_error(str(exc), 400)

    def do_PUT(self) -> None:
        path = unquote(urlparse(self.path).path)
        try:
            data = self.read_json()
            parts = path.strip("/").split("/")
            with connect_db() as conn:
                if len(parts) == 3 and parts[:2] == ["api", "articles"] and parts[2].isdigit():
                    article_id = int(parts[2])
                    old = conn.execute("SELECT article_id, title FROM articles WHERE article_id=?", (article_id,)).fetchone()
                    if not old:
                        return self.respond_error("Articolul nu a fost găsit.", 404)
                    title = str(data.get("title", "")).strip()
                    content = str(data.get("content", "")).strip()
                    category_id = int(data.get("category_id", 0))
                    status = data.get("status", "draft")
                    if not title or not content or status not in ("draft", "published"):
                        return self.respond_error("Completează titlul, textul și o stare validă.")
                    if not conn.execute("SELECT 1 FROM categories WHERE category_id=?", (category_id,)).fetchone():
                        return self.respond_error("Categoria nu a fost găsită.", 404)
                    published_at = now_iso() if status == "published" else None
                    conn.execute("UPDATE articles SET title=?,slug=?,summary=?,content=?,category_id=?,status=?,published_at=? WHERE article_id=?",
                                 (title, unique_slug(conn, title, article_id), str(data.get("summary", "")).strip(), content, category_id, status, published_at, article_id))
                    self.save_tags(conn, article_id, data.get("tags", ""))
                    return self.send_json({"updated": True})
                if len(parts) == 3 and parts[:2] == ["api", "categories"] and parts[2].isdigit():
                    category_id = int(parts[2])
                    name = str(data.get("name", "")).strip()
                    if not name:
                        return self.respond_error("Numele categoriei este obligatoriu.")
                    cur = conn.execute("UPDATE categories SET name=?,description=? WHERE category_id=?", (name, str(data.get("description", "")).strip(), category_id))
                    if cur.rowcount == 0:
                        return self.respond_error("Categoria nu a fost găsită.", 404)
                    return self.send_json({"updated": True})
                if len(parts) == 3 and parts[:2] == ["api", "comments"] and parts[2].isdigit():
                    comment_id = int(parts[2])
                    body = str(data.get("body", "")).strip()
                    if not body:
                        return self.respond_error("Comentariul nu poate fi gol.")
                    cur = conn.execute("UPDATE comments SET body=? WHERE comment_id=?", (body[:2000], comment_id))
                    if cur.rowcount == 0:
                        return self.respond_error("Comentariul nu a fost găsit.", 404)
                    return self.send_json({"updated": True})
            self.respond_error("Ruta nu a fost găsită.", 404)
        except sqlite3.IntegrityError:
            self.respond_error("Numele trebuie să fie unic.", 409)
        except (sqlite3.Error, ValueError, json.JSONDecodeError) as exc:
            self.respond_error(str(exc), 400)

    def do_DELETE(self) -> None:
        path = unquote(urlparse(self.path).path)
        parts = path.strip("/").split("/")
        if len(parts) != 3 or parts[0] != "api" or not parts[2].isdigit() or parts[1] not in ("articles", "categories", "comments"):
            return self.respond_error("Ruta nu a fost găsită.", 404)
        table, key = {"articles": ("articles", "article_id"), "categories": ("categories", "category_id"), "comments": ("comments", "comment_id")}[parts[1]]
        try:
            with connect_db() as conn:
                cur = conn.execute(f"DELETE FROM {table} WHERE {key}=?", (int(parts[2]),))
                if cur.rowcount == 0:
                    return self.respond_error("Elementul nu a fost găsit.", 404)
            self.send_json({"deleted": True})
        except sqlite3.IntegrityError:
            self.respond_error("Categoria are articole asociate. Mută articolele în altă categorie înainte de ștergere.", 409)

    @staticmethod
    def save_tags(conn: sqlite3.Connection, article_id: int, values: object) -> None:
        raw = values if isinstance(values, str) else ",".join(str(v) for v in values) if isinstance(values, list) else ""
        names = list(dict.fromkeys(name.strip()[:40] for name in raw.split(",") if name.strip()))[:8]
        conn.execute("DELETE FROM article_tags WHERE article_id=?", (article_id,))
        for name in names:
            conn.execute("INSERT OR IGNORE INTO tags(name) VALUES (?)", (name,))
            tag_id = conn.execute("SELECT tag_id FROM tags WHERE name=? COLLATE NOCASE", (name,)).fetchone()[0]
            conn.execute("INSERT OR IGNORE INTO article_tags(article_id,tag_id) VALUES (?,?)", (article_id, tag_id))

    def serve_static(self, path: str) -> None:
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        if rel.startswith("static/"):
            rel = rel[7:]
            target = STATIC / rel
        else:
            target = STATIC / rel
        try:
            resolved = target.resolve()
            if not resolved.is_relative_to(STATIC.resolve()) or not resolved.is_file():
                raise FileNotFoundError
            data = resolved.read_bytes()
        except (OSError, ValueError):
            self.send_error(404, "Pagina nu a fost găsită.")
            return
        content_type = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml"}.get(resolved.suffix, "application/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    init_db()
    print(f"Tribuna BD2 running at http://{HOST}:{PORT}")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()

