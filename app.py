"""Tribuna: publicație online de articole sportive (proiect Baze de date 2).

Pornire:  python app.py            (pe Windows și: py app.py)
Opțiuni:  --reset       șterge baza locală și o recreează cu datele demonstrative
          --port N      folosește alt port (implicit 8765)
          --no-browser  nu deschide automat browserul
          --db FISIER   folosește altă bază SQLite (de ex. baza mare pentru testele de performanță)
          --fara-indecsi  doar pentru comparația din etapa 4: pornește fără indecșii de performanță

Folosește doar biblioteca standard Python (3.8 sau mai nou), deci nu trebuie instalat nimic.
"""

from __future__ import annotations

import sys

if sys.version_info < (3, 8):
    print("Tribuna are nevoie de Python 3.8 sau mai nou. Versiunea găsită: " + sys.version.split()[0])
    sys.exit(1)

import argparse
import hashlib
import hmac
import json
import re
import secrets
import socket
import sqlite3
import threading
import webbrowser
from datetime import datetime, timedelta, timezone
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlparse

import fixtures
import rapoarte

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
DATA = ROOT / "data"
DB_PATH = DATA / "sport_articles.sqlite3"
SCHEMA_PATH = ROOT / "schema.sql"
HOST, DEFAULT_PORT = "127.0.0.1", 8765

SESSION_COOKIE = "tribuna_session"
SESSION_HOURS = 8
PBKDF2_ITERATIONS = 200_000

ADMIN, EDITOR, READER = "administrator", "editor", "cititor"
STAFF = (ADMIN, EDITOR)
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ApiError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


# ---------------------------------------------------------------- utilitare

def connect_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    # Etapa 4: dacă baza e ocupată de o scriere, cererea așteaptă până la 5 s în loc să dea eroare.
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


# Etapa 4: cererile API folosesc pe rând o singură conexiune SQLite, păstrată deschisă.
#  - deschiderea unei conexiuni noi la fiecare cerere costa timp și pornea mereu cu cache-ul gol;
#  - când mai multe fire de execuție rulau interogări în paralel, ele se blocau reciproc
#    (GIL-ul Python + blocările SQLite) și debitul scădea de câteva ori (măsurat în load test).
# SQLite acceptă oricum un singur scriitor odată, iar Python execută un singur fir odată,
# așa că rularea pe rând nu pierde paralelism real, dar elimină concurența inutilă.
DB_LOCK = threading.Lock()
_shared_conn: Optional[sqlite3.Connection] = None


def shared_db() -> sqlite3.Connection:
    """Conexiunea comună; se apelează doar cu DB_LOCK luat."""
    global _shared_conn
    if _shared_conn is None:
        conn = sqlite3.connect(str(DB_PATH), timeout=5, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")
        _shared_conn = conn
    return _shared_conn


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = value.translate(str.maketrans("ăâîșşțţ", "aaisstt"))
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value or "articol"


def unique_slug(conn: sqlite3.Connection, title: str, article_id: Optional[int] = None) -> str:
    base = slugify(title)
    candidate, suffix = base, 2
    while True:
        row = conn.execute("SELECT article_id FROM articles WHERE slug = ?", (candidate,)).fetchone()
        if row is None or (article_id is not None and row["article_id"] == article_id):
            return candidate
        candidate = "{}-{}".format(base, suffix)
        suffix += 1


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return "pbkdf2_sha256${}${}${}".format(PBKDF2_ITERATIONS, salt.hex(), digest.hex())


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations))
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- baza de date

def init_db(reset: bool = False, without_indexes: bool = False) -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if reset and DB_PATH.exists():
        DB_PATH.unlink()
        for extra in (Path(str(DB_PATH) + "-wal"), Path(str(DB_PATH) + "-shm")):
            if extra.exists():
                extra.unlink()
        print("Baza locală a fost ștearsă și va fi recreată cu datele demonstrative.")
    conn = connect_db()
    try:
        # Etapa 4: modul WAL permite citiri în paralel cu o scriere (se păstrează în fișierul bazei).
        conn.execute("PRAGMA journal_mode = WAL")
        # Schema folosește CREATE ... IF NOT EXISTS, deci o bază veche primește aici și indecșii noi.
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        if without_indexes:
            drop_performance_indexes(conn)
        if not conn.execute("SELECT COUNT(*) FROM roles").fetchone()[0]:
            fixtures.load_fixtures(conn, hash_password, unique_slug)
        else:
            # Bazele create în etapa 2 nu au parole: setăm parolele demo pentru conturile cunoscute.
            for row in conn.execute("SELECT user_id, email FROM users WHERE password_hash = ''").fetchall():
                password = fixtures.DEMO_PASSWORDS.get(row["email"], secrets.token_urlsafe(12))
                conn.execute("UPDATE users SET password_hash=? WHERE user_id=?", (hash_password(password), row["user_id"]))
        conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now_iso(),))
        conn.commit()
        # Actualizează statisticile folosite de planificatorul de interogări (ANALYZE, doar unde e nevoie).
        conn.execute("PRAGMA optimize")
    finally:
        conn.close()


def drop_performance_indexes(conn: sqlite3.Connection) -> List[str]:
    """Șterge indecșii adăugați în etapa 4 (numele încep cu idx_). Folosit doar la comparații."""
    names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'idx\\_%' ESCAPE '\\'")]
    for name in names:
        conn.execute('DROP INDEX "{}"'.format(name))
    conn.commit()
    return names


LIST_LIMIT, MAX_LIST_LIMIT = 50, 200


def article_rows(conn: sqlite3.Connection, query: str = "", category_id: Optional[int] = None,
                 include_drafts: bool = False, article_id: Optional[int] = None,
                 limit: Optional[int] = None, offset: int = 0) -> List[Dict[str, Any]]:
    conditions: List[str] = []
    values: List[Any] = []
    if not include_drafts:
        conditions.append("a.status = 'published'")
    if query:
        like = "%{}%".format(query)
        conditions.append("(a.title LIKE ? OR a.summary LIKE ? OR a.content LIKE ?)")
        values.extend([like, like, like])
    if category_id:
        conditions.append("a.category_id = ?")
        values.append(category_id)
    if article_id:
        conditions.append("a.article_id = ?")
        values.append(article_id)
    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    # Etapa 4: lista publică se sortează exact după expresia din indexul idx_articles_status_data,
    # așa că SQLite citește articolele direct în ordine din index, fără sortare separată.
    order = "COALESCE(a.published_at, a.created_at) DESC"
    if include_drafts:
        order = "CASE a.status WHEN 'published' THEN 0 ELSE 1 END, " + order
    paging = ""
    if limit is not None:
        paging = " LIMIT ? OFFSET ?"
        values.extend([limit, offset])
    # Conținutul complet se trimite doar pentru un singur articol; lista are nevoie doar de rezumat.
    content = "a.content" if article_id else "'' AS content"
    rows = conn.execute(
        """SELECT a.article_id, a.title, a.slug, a.summary, {}, a.status, a.created_at, a.published_at,
                  a.author_id, c.category_id, c.name AS category, u.display_name AS author,
                  (SELECT COUNT(*) FROM comments cm WHERE cm.article_id=a.article_id AND cm.status='visible') AS comment_count,
                  (SELECT COUNT(*) FROM reactions r WHERE r.article_id=a.article_id) AS reaction_count,
                  COALESCE((SELECT GROUP_CONCAT(t.name, '||') FROM article_tags at JOIN tags t ON t.tag_id=at.tag_id
                            WHERE at.article_id=a.article_id), '') AS tags
           FROM articles a JOIN categories c ON c.category_id=a.category_id JOIN users u ON u.user_id=a.author_id
           {} ORDER BY {}{}""".format(content, where, order, paging),
        values,
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["tags"] = [t for t in row["tags"].split("||") if t]
        result.append(item)
    return result


# ---------------------------------------------------------------- server HTTP

class FileDownload:
    """Răspuns de tip fișier (rapoartele din etapa 5), trimis în locul unui JSON."""

    def __init__(self, data: bytes, content_type: str, filename: str) -> None:
        self.data, self.content_type, self.filename = data, content_type, filename


class Handler(BaseHTTPRequestHandler):
    server_version = "TribunaBD2/2.0"

    def log_message(self, _format: str, *_args: object) -> None:
        return

    # --- răspunsuri
    def send_json(self, payload: object, status: int = 200, headers: Optional[List[Tuple[str, str]]] = None) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for name, value in headers or []:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def send_file(self, download: "FileDownload") -> None:
        self.send_response(200)
        self.send_header("Content-Type", download.content_type)
        self.send_header("Content-Length", str(len(download.data)))
        self.send_header("Content-Disposition", 'attachment; filename="{}"'.format(download.filename))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(download.data)

    def read_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length > 1_000_000:
            raise ApiError("Cererea este prea mare.", 413)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            value = json.loads(raw.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ApiError("Corpul cererii nu este JSON valid.")
        if not isinstance(value, dict):
            raise ApiError("Corpul cererii trebuie să fie un obiect JSON.")
        return value

    # --- autentificare
    def session_token(self) -> Optional[str]:
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except Exception:
            return None
        morsel = cookie.get(SESSION_COOKIE)
        return morsel.value if morsel else None

    def load_user(self, conn: sqlite3.Connection) -> Optional[Dict[str, Any]]:
        token = self.session_token()
        if not token:
            return None
        row = conn.execute(
            """SELECT u.user_id, u.display_name, u.email, r.name AS role
               FROM sessions s JOIN users u ON u.user_id=s.user_id JOIN roles r ON r.role_id=u.role_id
               WHERE s.session_id=? AND s.expires_at>? AND u.is_active=1""",
            (token_hash(token), now_iso()),
        ).fetchone()
        return dict(row) if row else None

    def require_login(self) -> Dict[str, Any]:
        if not self.user:
            raise ApiError("Trebuie să fii autentificat pentru această acțiune.", 401)
        return self.user

    def require_role(self, *roles: str) -> Dict[str, Any]:
        user = self.require_login()
        if user["role"] not in roles:
            raise ApiError("Rolul tău ({}) nu are drept pentru această acțiune.".format(user["role"]), 403)
        return user

    def is_staff(self) -> bool:
        return bool(self.user and self.user["role"] in STAFF)

    def can_edit_article(self, author_id: int) -> bool:
        if not self.user:
            return False
        return self.user["role"] == ADMIN or (self.user["role"] == EDITOR and self.user["user_id"] == author_id)

    def cookie_header(self, token: str, max_age: int) -> Tuple[str, str]:
        return ("Set-Cookie", "{}={}; Path=/; HttpOnly; SameSite=Strict; Max-Age={}".format(SESSION_COOKIE, token, max_age))

    def start_session(self, conn: sqlite3.Connection, user_id: int) -> None:
        token = secrets.token_urlsafe(32)
        expires = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(hours=SESSION_HOURS)
        conn.execute("INSERT INTO sessions(session_id, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                     (token_hash(token), user_id, now_iso(), expires.isoformat()))
        self.extra_headers.append(self.cookie_header(token, SESSION_HOURS * 3600))

    # --- dispecer
    def do_GET(self) -> None:
        self.dispatch("GET")

    def do_POST(self) -> None:
        self.dispatch("POST")

    def do_PUT(self) -> None:
        self.dispatch("PUT")

    def do_DELETE(self) -> None:
        self.dispatch("DELETE")

    def dispatch(self, method: str) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        if not path.startswith("/api/"):
            if method == "GET":
                return self.serve_static(path)
            return self.send_json({"error": "Metoda nu este permisă."}, 405)
        self.extra_headers: List[Tuple[str, str]] = []
        self.user: Optional[Dict[str, Any]] = None
        try:
            if method != "GET" and "application/json" not in self.headers.get("Content-Type", ""):
                raise ApiError("Cererile de modificare trebuie trimise ca JSON.", 415)
            data = self.read_json() if method in ("POST", "PUT") else {}
        except ApiError as exc:
            return self.send_json({"error": exc.message}, exc.status)
        parts = path.strip("/").split("/")[1:]
        # Etapa 4: o singură conexiune, folosită pe rând de cereri (vezi DB_LOCK). Corpul cererii a fost
        # citit mai sus și răspunsul se trimite mai jos, în afara blocării, ca un client lent să nu țină baza ocupată.
        with DB_LOCK:
            conn = shared_db()
            try:
                self.user = self.load_user(conn)
                payload, status = self.route(conn, method, parts, parse_qs(parsed.query), data)
                conn.commit()
            except ApiError as exc:
                payload, status = {"error": exc.message}, exc.status
            except sqlite3.IntegrityError:
                payload, status = {"error": "Operația încalcă o constrângere a bazei de date (valoare duplicată sau înregistrare folosită în altă parte)."}, 409
            except (sqlite3.Error, ValueError) as exc:
                payload, status = {"error": str(exc)}, 400
            finally:
                if conn.in_transaction:
                    conn.rollback()
        headers = self.extra_headers if 200 <= status < 300 else []
        if isinstance(payload, FileDownload):
            return self.send_file(payload)
        self.send_json(payload, status, headers)

    def route(self, conn: sqlite3.Connection, method: str, parts: List[str], params: Dict[str, List[str]], data: Dict[str, Any]) -> Tuple[object, int]:
        n = len(parts)
        res = parts[0] if parts else ""
        item_id = int(parts[1]) if n >= 2 and parts[1].isdigit() else None

        if res == "auth" and n == 2:
            return self.auth_route(conn, method, parts[1], data)
        if res == "metrics" and n == 1 and method == "GET":
            return self.metrics(conn), 200
        if res == "articles":
            if n == 1 and method == "GET":
                return self.list_articles(conn, params), 200
            if n == 1 and method == "POST":
                return self.create_article(conn, data), 201
            if n == 2 and item_id:
                if method == "GET":
                    return self.get_article(conn, item_id), 200
                if method == "PUT":
                    return self.update_article(conn, item_id, data), 200
                if method == "DELETE":
                    return self.delete_article(conn, item_id), 200
            if n == 3 and item_id and method == "POST":
                if parts[2] == "comments":
                    return self.add_comment(conn, item_id, data), 201
                if parts[2] == "reactions":
                    return self.toggle_reaction(conn, item_id, data)
        if res == "categories":
            if n == 1 and method == "GET":
                return self.list_categories(conn), 200
            if n == 1 and method == "POST":
                return self.save_category(conn, None, data), 201
            if n == 2 and item_id and method == "PUT":
                return self.save_category(conn, item_id, data), 200
            if n == 2 and item_id and method == "DELETE":
                return self.delete_category(conn, item_id), 200
        if res == "comments" and n == 2 and item_id:
            if method == "PUT":
                return self.update_comment(conn, item_id, data), 200
            if method == "DELETE":
                return self.delete_comment(conn, item_id), 200
        if res == "reports" and method == "GET":
            return self.reports_route(conn, parts[1] if n == 2 else None), 200
        if res == "roles" and n == 1 and method == "GET":
            self.require_role(ADMIN)
            return [dict(r) for r in conn.execute("SELECT role_id, name, description FROM roles ORDER BY role_id")], 200
        if res == "users":
            if n == 1 and method == "GET":
                return self.list_users(conn), 200
            if n == 1 and method == "POST":
                return self.create_user(conn, data), 201
            if n == 2 and item_id and method == "PUT":
                return self.update_user(conn, item_id, data), 200
            if n == 2 and item_id and method == "DELETE":
                return self.delete_user(conn, item_id), 200
        raise ApiError("Ruta nu a fost găsită.", 404)

    # --- autentificare: /api/auth/...
    def auth_route(self, conn: sqlite3.Connection, method: str, action: str, data: Dict[str, Any]) -> Tuple[object, int]:
        if action == "me" and method == "GET":
            return {"user": self.user}, 200
        if action == "login" and method == "POST":
            email = str(data.get("email", "")).strip().lower()
            password = str(data.get("password", ""))
            row = conn.execute("SELECT user_id, password_hash, is_active FROM users WHERE email=?", (email,)).fetchone()
            if not row or not verify_password(password, row["password_hash"]):
                raise ApiError("Email sau parolă greșită.", 401)
            if not row["is_active"]:
                raise ApiError("Contul este dezactivat. Contactează administratorul.", 403)
            self.start_session(conn, row["user_id"])
            self.user = self.user_by_id(conn, row["user_id"])
            return {"user": self.user}, 200
        if action == "logout" and method == "POST":
            token = self.session_token()
            if token:
                conn.execute("DELETE FROM sessions WHERE session_id=?", (token_hash(token),))
            self.extra_headers.append(self.cookie_header("", 0))
            return {"user": None}, 200
        if action == "register" and method == "POST":
            name, email, password = self.validate_account(data, password_required=True)
            role_id = conn.execute("SELECT role_id FROM roles WHERE name=?", (READER,)).fetchone()[0]
            if conn.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
                raise ApiError("Există deja un cont cu acest email.", 409)
            cur = conn.execute("INSERT INTO users(role_id, display_name, email, password_hash) VALUES (?, ?, ?, ?)",
                               (role_id, name, email, hash_password(password)))
            self.start_session(conn, cur.lastrowid)
            self.user = self.user_by_id(conn, cur.lastrowid)
            return {"user": self.user}, 201
        raise ApiError("Ruta nu a fost găsită.", 404)

    @staticmethod
    def user_by_id(conn: sqlite3.Connection, user_id: int) -> Dict[str, Any]:
        row = conn.execute("""SELECT u.user_id, u.display_name, u.email, r.name AS role FROM users u
                              JOIN roles r ON r.role_id=u.role_id WHERE u.user_id=?""", (user_id,)).fetchone()
        return dict(row)

    @staticmethod
    def validate_account(data: Dict[str, Any], password_required: bool) -> Tuple[str, str, str]:
        name = str(data.get("display_name", "")).strip()[:80]
        email = str(data.get("email", "")).strip().lower()[:120]
        password = str(data.get("password", "") or "")
        if not name:
            raise ApiError("Numele este obligatoriu.")
        if not EMAIL_RE.match(email):
            raise ApiError("Adresa de email nu este validă.")
        if (password_required or password) and len(password) < 6:
            raise ApiError("Parola trebuie să aibă cel puțin 6 caractere.")
        return name, email, password

    # --- articole
    def list_articles(self, conn: sqlite3.Connection, params: Dict[str, List[str]]) -> List[Dict[str, Any]]:
        q = params.get("q", [""])[0].strip()[:120]
        raw_category = params.get("category", [""])[0]
        cat_id = int(raw_category) if raw_category.isdigit() else None
        include_drafts = params.get("all", [""])[0] == "1" and self.is_staff()
        # Etapa 4: paginare, ca o cerere să nu întoarcă mii de articole deodată.
        raw_limit, raw_offset = params.get("limit", [""])[0], params.get("offset", [""])[0]
        limit = min(int(raw_limit), MAX_LIST_LIMIT) if raw_limit.isdigit() and int(raw_limit) > 0 else LIST_LIMIT
        offset = int(raw_offset) if raw_offset.isdigit() else 0
        rows = article_rows(conn, q, cat_id, include_drafts, limit=limit, offset=offset)
        for row in rows:
            row["can_edit"] = self.can_edit_article(row["author_id"])
        return rows

    def get_article(self, conn: sqlite3.Connection, article_id: int) -> Dict[str, Any]:
        found = article_rows(conn, include_drafts=True, article_id=article_id)
        if not found or (found[0]["status"] == "draft" and not self.is_staff()):
            raise ApiError("Articolul nu a fost găsit.", 404)
        article = found[0]
        article["can_edit"] = self.can_edit_article(article["author_id"])
        comments = []
        for row in conn.execute("""SELECT cm.comment_id, cm.user_id, cm.body, cm.created_at, u.display_name AS author
                                   FROM comments cm JOIN users u ON u.user_id=cm.user_id
                                   WHERE cm.article_id=? AND cm.status='visible' ORDER BY cm.created_at DESC""", (article_id,)):
            item = dict(row)
            own = bool(self.user and self.user["user_id"] == row["user_id"])
            item["can_edit"] = own
            item["can_delete"] = own or self.is_staff()
            comments.append(item)
        reacted = False
        if self.user:
            reacted = conn.execute("SELECT 1 FROM reactions WHERE article_id=? AND user_id=? AND kind='like'",
                                   (article_id, self.user["user_id"])).fetchone() is not None
        return {"article": article, "comments": comments, "reacted": reacted}

    def article_input(self, conn: sqlite3.Connection, data: Dict[str, Any]) -> Tuple[str, str, str, int, str]:
        title = str(data.get("title", "")).strip()[:140]
        content = str(data.get("content", "")).strip()
        summary = str(data.get("summary", "")).strip()[:220]
        try:
            category_id = int(data.get("category_id", 0))
        except (TypeError, ValueError):
            category_id = 0
        status = data.get("status", "draft")
        if not title or not content:
            raise ApiError("Completează titlul și textul articolului.")
        if status not in ("draft", "published"):
            raise ApiError("Starea articolului nu este validă.")
        if not conn.execute("SELECT 1 FROM categories WHERE category_id=?", (category_id,)).fetchone():
            raise ApiError("Alege o categorie existentă.")
        return title, content, summary, category_id, status

    def create_article(self, conn: sqlite3.Connection, data: Dict[str, Any]) -> Dict[str, Any]:
        user = self.require_role(*STAFF)
        title, content, summary, category_id, status = self.article_input(conn, data)
        published_at = now_iso() if status == "published" else None
        cur = conn.execute(
            "INSERT INTO articles(author_id,category_id,title,slug,summary,content,status,published_at) VALUES (?,?,?,?,?,?,?,?)",
            (user["user_id"], category_id, title, unique_slug(conn, title), summary, content, status, published_at))
        self.save_tags(conn, cur.lastrowid, data.get("tags", ""))
        return {"article_id": cur.lastrowid}

    def owned_article(self, conn: sqlite3.Connection, article_id: int) -> sqlite3.Row:
        self.require_role(*STAFF)
        row = conn.execute("SELECT article_id, author_id, status, published_at FROM articles WHERE article_id=?", (article_id,)).fetchone()
        if not row:
            raise ApiError("Articolul nu a fost găsit.", 404)
        if not self.can_edit_article(row["author_id"]):
            raise ApiError("Un editor poate modifica doar articolele proprii.", 403)
        return row

    def update_article(self, conn: sqlite3.Connection, article_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        old = self.owned_article(conn, article_id)
        title, content, summary, category_id, status = self.article_input(conn, data)
        if status == "published":
            published_at = old["published_at"] if old["status"] == "published" and old["published_at"] else now_iso()
        else:
            published_at = None
        conn.execute("UPDATE articles SET title=?,slug=?,summary=?,content=?,category_id=?,status=?,published_at=? WHERE article_id=?",
                     (title, unique_slug(conn, title, article_id), summary, content, category_id, status, published_at, article_id))
        self.save_tags(conn, article_id, data.get("tags", ""))
        return {"updated": True}

    def delete_article(self, conn: sqlite3.Connection, article_id: int) -> Dict[str, Any]:
        self.owned_article(conn, article_id)
        conn.execute("DELETE FROM articles WHERE article_id=?", (article_id,))
        return {"deleted": True}

    @staticmethod
    def save_tags(conn: sqlite3.Connection, article_id: int, values: object) -> None:
        if isinstance(values, list):
            raw = ",".join(str(v) for v in values)
        else:
            raw = values if isinstance(values, str) else ""
        names = list(dict.fromkeys(name.strip()[:40] for name in raw.split(",") if name.strip()))[:8]
        conn.execute("DELETE FROM article_tags WHERE article_id=?", (article_id,))
        for name in names:
            conn.execute("INSERT OR IGNORE INTO tags(name) VALUES (?)", (name,))
            tag_id = conn.execute("SELECT tag_id FROM tags WHERE name=? COLLATE NOCASE", (name,)).fetchone()[0]
            conn.execute("INSERT OR IGNORE INTO article_tags(article_id,tag_id) VALUES (?,?)", (article_id, tag_id))

    # --- comentarii și reacții
    def visible_article(self, conn: sqlite3.Connection, article_id: int) -> None:
        row = conn.execute("SELECT status FROM articles WHERE article_id=?", (article_id,)).fetchone()
        if not row or (row["status"] == "draft" and not self.is_staff()):
            raise ApiError("Articolul nu a fost găsit.", 404)

    def add_comment(self, conn: sqlite3.Connection, article_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        user = self.require_login()
        self.visible_article(conn, article_id)
        body = str(data.get("body", "")).strip()
        if not body:
            raise ApiError("Comentariul nu poate fi gol.")
        cur = conn.execute("INSERT INTO comments(article_id,user_id,body,created_at) VALUES (?,?,?,?)",
                           (article_id, user["user_id"], body[:2000], now_iso()))
        return {"comment_id": cur.lastrowid}

    def comment_row(self, conn: sqlite3.Connection, comment_id: int) -> sqlite3.Row:
        self.require_login()
        row = conn.execute("SELECT comment_id, user_id FROM comments WHERE comment_id=?", (comment_id,)).fetchone()
        if not row:
            raise ApiError("Comentariul nu a fost găsit.", 404)
        return row

    def update_comment(self, conn: sqlite3.Connection, comment_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        row = self.comment_row(conn, comment_id)
        if row["user_id"] != self.user["user_id"]:
            raise ApiError("Poți modifica doar comentariile tale.", 403)
        body = str(data.get("body", "")).strip()
        if not body:
            raise ApiError("Comentariul nu poate fi gol.")
        conn.execute("UPDATE comments SET body=? WHERE comment_id=?", (body[:2000], comment_id))
        return {"updated": True}

    def delete_comment(self, conn: sqlite3.Connection, comment_id: int) -> Dict[str, Any]:
        row = self.comment_row(conn, comment_id)
        if row["user_id"] != self.user["user_id"] and not self.is_staff():
            raise ApiError("Poți șterge doar comentariile tale. Editorii și administratorii pot modera orice comentariu.", 403)
        conn.execute("DELETE FROM comments WHERE comment_id=?", (comment_id,))
        return {"deleted": True}

    def toggle_reaction(self, conn: sqlite3.Connection, article_id: int, data: Dict[str, Any]) -> Tuple[object, int]:
        user = self.require_login()
        self.visible_article(conn, article_id)
        kind = data.get("kind", "like")
        if kind not in ("like", "applause", "fire"):
            raise ApiError("Tipul reacției nu este valid.")
        existing = conn.execute("SELECT reaction_id FROM reactions WHERE article_id=? AND user_id=? AND kind=?",
                                (article_id, user["user_id"], kind)).fetchone()
        if existing:
            conn.execute("DELETE FROM reactions WHERE reaction_id=?", (existing["reaction_id"],))
            return {"active": False}, 200
        conn.execute("INSERT INTO reactions(article_id,user_id,kind) VALUES (?,?,?)", (article_id, user["user_id"], kind))
        return {"active": True}, 201

    # --- categorii
    @staticmethod
    def list_categories(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
        rows = conn.execute("""SELECT c.category_id, c.name, c.description, COUNT(a.article_id) AS article_count
                               FROM categories c LEFT JOIN articles a ON a.category_id=c.category_id
                               GROUP BY c.category_id ORDER BY c.name""").fetchall()
        return [dict(r) for r in rows]

    def save_category(self, conn: sqlite3.Connection, category_id: Optional[int], data: Dict[str, Any]) -> Dict[str, Any]:
        self.require_role(*STAFF)
        name = str(data.get("name", "")).strip()[:50]
        description = str(data.get("description", "")).strip()[:300]
        if not name:
            raise ApiError("Numele categoriei este obligatoriu.")
        clash = conn.execute("SELECT category_id FROM categories WHERE name=? COLLATE NOCASE", (name,)).fetchone()
        if clash and clash["category_id"] != category_id:
            raise ApiError("Există deja o categorie cu acest nume.", 409)
        if category_id is None:
            cur = conn.execute("INSERT INTO categories(name,description) VALUES (?,?)", (name, description))
            return {"category_id": cur.lastrowid}
        cur = conn.execute("UPDATE categories SET name=?,description=? WHERE category_id=?", (name, description, category_id))
        if cur.rowcount == 0:
            raise ApiError("Categoria nu a fost găsită.", 404)
        return {"updated": True}

    def delete_category(self, conn: sqlite3.Connection, category_id: int) -> Dict[str, Any]:
        self.require_role(*STAFF)
        try:
            cur = conn.execute("DELETE FROM categories WHERE category_id=?", (category_id,))
        except sqlite3.IntegrityError:
            raise ApiError("Categoria are articole asociate. Mută articolele în altă categorie înainte de ștergere.", 409)
        if cur.rowcount == 0:
            raise ApiError("Categoria nu a fost găsită.", 404)
        return {"deleted": True}

    # --- utilizatori (doar administrator)
    def list_users(self, conn: sqlite3.Connection) -> List[Dict[str, Any]]:
        self.require_role(ADMIN)
        rows = conn.execute("""SELECT u.user_id, u.display_name, u.email, u.is_active, u.role_id, r.name AS role,
                                      (SELECT COUNT(*) FROM articles a WHERE a.author_id=u.user_id) AS article_count,
                                      (SELECT COUNT(*) FROM comments c WHERE c.user_id=u.user_id) AS comment_count
                               FROM users u JOIN roles r ON r.role_id=u.role_id ORDER BY r.role_id, u.display_name""").fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def role_id(conn: sqlite3.Connection, value: object) -> int:
        try:
            role_id = int(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            role_id = 0
        if not conn.execute("SELECT 1 FROM roles WHERE role_id=?", (role_id,)).fetchone():
            raise ApiError("Rolul ales nu există.")
        return role_id

    def create_user(self, conn: sqlite3.Connection, data: Dict[str, Any]) -> Dict[str, Any]:
        self.require_role(ADMIN)
        name, email, password = self.validate_account(data, password_required=True)
        role_id = self.role_id(conn, data.get("role_id"))
        if conn.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            raise ApiError("Există deja un cont cu acest email.", 409)
        cur = conn.execute("INSERT INTO users(role_id, display_name, email, password_hash, is_active) VALUES (?, ?, ?, ?, ?)",
                           (role_id, name, email, hash_password(password), 1 if data.get("is_active", True) else 0))
        return {"user_id": cur.lastrowid}

    def update_user(self, conn: sqlite3.Connection, user_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        admin = self.require_role(ADMIN)
        if not conn.execute("SELECT 1 FROM users WHERE user_id=?", (user_id,)).fetchone():
            raise ApiError("Utilizatorul nu a fost găsit.", 404)
        name, email, password = self.validate_account(data, password_required=False)
        role_id = self.role_id(conn, data.get("role_id"))
        is_active = 1 if data.get("is_active", True) else 0
        if user_id == admin["user_id"]:
            admin_role = conn.execute("SELECT role_id FROM roles WHERE name=?", (ADMIN,)).fetchone()[0]
            if role_id != admin_role or not is_active:
                raise ApiError("Nu îți poți scoate singur rolul de administrator și nici nu îți poți dezactiva contul.")
        clash = conn.execute("SELECT user_id FROM users WHERE email=?", (email,)).fetchone()
        if clash and clash["user_id"] != user_id:
            raise ApiError("Există deja un cont cu acest email.", 409)
        conn.execute("UPDATE users SET display_name=?, email=?, role_id=?, is_active=? WHERE user_id=?",
                     (name, email, role_id, is_active, user_id))
        if password:
            conn.execute("UPDATE users SET password_hash=? WHERE user_id=?", (hash_password(password), user_id))
        if user_id != admin["user_id"] and (not is_active or password):
            # contul dezactivat sau cu parola schimbată este delogat imediat
            conn.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
        return {"updated": True}

    def delete_user(self, conn: sqlite3.Connection, user_id: int) -> Dict[str, Any]:
        admin = self.require_role(ADMIN)
        if user_id == admin["user_id"]:
            raise ApiError("Nu îți poți șterge propriul cont.")
        try:
            cur = conn.execute("DELETE FROM users WHERE user_id=?", (user_id,))
        except sqlite3.IntegrityError:
            raise ApiError("Utilizatorul are articole, comentarii sau reacții. Dezactivează contul în loc să-l ștergi.", 409)
        if cur.rowcount == 0:
            raise ApiError("Utilizatorul nu a fost găsit.", 404)
        return {"deleted": True}

    # --- etapa 5: rapoarte (/api/reports, /api/reports/<nume>, /api/reports/<nume>.<csv|xlsx|pdf>)
    def reports_route(self, conn: sqlite3.Connection, target: Optional[str]) -> object:
        user = self.require_role(*STAFF)
        if target is None:
            return rapoarte.available_reports(user["role"])
        name, _, fmt = target.partition(".")
        spec = rapoarte.REPORTS.get(name)
        if spec is None:
            raise ApiError("Raportul nu există.", 404)
        if user["role"] not in spec["roles"]:
            raise ApiError("Rolul tău ({}) nu are acces la acest raport.".format(user["role"]), 403)
        if not fmt:
            # Previzualizare în pagină: primele rânduri, ca JSON.
            spec, rows = rapoarte.run_report(conn, name)
            return {"name": name, "title": spec["title"], "description": spec["description"],
                    "columns": [{"label": label, "type": kind} for _, label, kind in spec["columns"]],
                    "rows": rows[:100], "total_rows": len(rows), "totals": rapoarte.totals_row(spec, rows)}
        if fmt not in rapoarte.FORMATS:
            raise ApiError("Format necunoscut. Folosește csv, xlsx sau pdf.", 400)
        generated_by = "{} ({})".format(user["display_name"], user["role"])
        data, content_type, filename = rapoarte.export(conn, name, fmt, generated_by)
        return FileDownload(data, content_type, filename)

    # --- statistici pentru pagina „Modelul datelor”
    @staticmethod
    def metrics(conn: sqlite3.Connection) -> Dict[str, int]:
        tables = ["roles", "users", "sessions", "categories", "articles", "tags", "article_tags", "comments", "reactions"]
        return {t: conn.execute("SELECT COUNT(*) FROM {}".format(t)).fetchone()[0] for t in tables}

    # --- fișiere statice
    def serve_static(self, path: str) -> None:
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        if rel.startswith("static/"):
            rel = rel[len("static/"):]
        static_root = STATIC.resolve()
        try:
            resolved = (STATIC / rel).resolve()
            if static_root not in resolved.parents or not resolved.is_file():
                raise FileNotFoundError
            data = resolved.read_bytes()
        except (OSError, ValueError):
            self.send_error(404, "Pagina nu a fost gasita.")
            return
        content_type = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
                        ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml"}.get(resolved.suffix, "application/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


class Server(ThreadingHTTPServer):
    # Etapa 4: coada implicită a socket-ului are doar 5 locuri; la zeci de utilizatori simultani
    # conexiunile în plus erau respinse („connection reset”). Mărim coada.
    request_queue_size = 128
    daemon_threads = True


def find_free_port(start: int) -> int:
    for port in range(start, start + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((HOST, port))
                return port
            except OSError:
                continue
    raise SystemExit("Nu am găsit un port liber între {} și {}.".format(start, start + 19))


def main() -> None:
    parser = argparse.ArgumentParser(description="Tribuna: site de articole sportive (Baze de date 2)")
    parser.add_argument("--reset", action="store_true", help="recreează baza locală cu datele demonstrative")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="portul serverului (implicit 8765)")
    parser.add_argument("--no-browser", action="store_true", help="nu deschide automat browserul")
    parser.add_argument("--db", help="calea către altă bază SQLite (implicit data/sport_articles.sqlite3)")
    parser.add_argument("--fara-indecsi", action="store_true", help="etapa 4: pornește fără indecșii de performanță, pentru comparație")
    args = parser.parse_args()

    global DB_PATH
    if args.db:
        DB_PATH = Path(args.db).resolve()

    init_db(reset=args.reset, without_indexes=args.fara_indecsi)
    if args.fara_indecsi:
        print("ATENTIE: serverul ruleaza FARA indecsii de performanta (mod de comparatie, etapa 4).")
    port = find_free_port(args.port)
    server = Server((HOST, port), Handler)
    url = "http://{}:{}".format(HOST, port)
    print("Tribuna ruleaza la " + url)
    print("Conturi demo: admin@demo.local / admin123, editor@demo.local / editor123, cititor1@demo.local / cititor123")
    print("Opreste serverul cu Ctrl+C.")
    if not args.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer oprit.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
