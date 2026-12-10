-- Tribuna: schema bazei de date (SQLite)
-- 9 tabele: roles, users, sessions, categories, articles, tags, article_tags, comments, reactions
-- 10 indecși suplimentari pentru performanță (etapa 4), la finalul fișierului

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS roles (
    role_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    role_id INTEGER NOT NULL REFERENCES roles(role_id) ON DELETE RESTRICT,
    display_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

-- Etapa 3: sesiunile de autentificare. Se păstrează doar hash-ul SHA-256 al tokenului din cookie.
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS categories (
    category_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    description TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS articles (
    article_id INTEGER PRIMARY KEY AUTOINCREMENT,
    author_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    category_id INTEGER NOT NULL REFERENCES categories(category_id) ON DELETE RESTRICT,
    title TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    summary TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'published')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TEXT
);

CREATE TABLE IF NOT EXISTS tags (
    tag_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE
);

CREATE TABLE IF NOT EXISTS article_tags (
    article_id INTEGER NOT NULL REFERENCES articles(article_id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(tag_id) ON DELETE CASCADE,
    PRIMARY KEY (article_id, tag_id)
);

CREATE TABLE IF NOT EXISTS comments (
    comment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER NOT NULL REFERENCES articles(article_id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    body TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'visible' CHECK (status IN ('visible', 'hidden')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reactions (
    reaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER NOT NULL REFERENCES articles(article_id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    kind TEXT NOT NULL DEFAULT 'like' CHECK (kind IN ('like', 'applause', 'fire')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, article_id, kind)
);


-- ---------------------------------------------------------------------------
-- Etapa 4: indecși pentru performanță
-- SQLite creează automat indecși doar pentru PRIMARY KEY și UNIQUE.
-- Cheile străine NU primesc index automat, așa că îi adăugăm pentru coloanele
-- folosite în JOIN-uri, filtre (WHERE), sortări (ORDER BY) și subinterogări COUNT(*).
-- Fiecare index este justificat în DOCUMENTATIE.md, secțiunea „4. Performanță”.
-- ---------------------------------------------------------------------------

-- Lista publică: WHERE status='published' ORDER BY data publicării DESC (index pe expresie).
CREATE INDEX IF NOT EXISTS idx_articles_status_data
    ON articles(status, COALESCE(published_at, created_at) DESC);

-- Filtrul pe categorie: WHERE category_id=? AND status='published' ORDER BY data.
CREATE INDEX IF NOT EXISTS idx_articles_categorie_status_data
    ON articles(category_id, status, COALESCE(published_at, created_at) DESC);

-- Articolele unui autor (numărul de articole din pagina Utilizatori, verificarea ON DELETE RESTRICT).
CREATE INDEX IF NOT EXISTS idx_articles_autor ON articles(author_id);

-- Comentariile unui articol: COUNT(*) vizibile în listă și lista sortată din pagina articolului.
CREATE INDEX IF NOT EXISTS idx_comments_articol_status_data
    ON comments(article_id, status, created_at DESC);

-- Comentariile unui utilizator (pagina Utilizatori, verificarea ON DELETE RESTRICT).
CREATE INDEX IF NOT EXISTS idx_comments_utilizator ON comments(user_id);

-- Numărul de reacții al unui articol. Indexul UNIQUE(user_id, article_id, kind) începe cu user_id,
-- deci nu ajută la căutarea după article_id.
CREATE INDEX IF NOT EXISTS idx_reactions_articol ON reactions(article_id);

-- Articolele cu o anumită etichetă și ștergerea în cascadă a unei etichete.
-- Cheia primară (article_id, tag_id) acoperă deja căutarea după article_id.
CREATE INDEX IF NOT EXISTS idx_article_tags_eticheta ON article_tags(tag_id);

-- Utilizatorii unui rol.
CREATE INDEX IF NOT EXISTS idx_users_rol ON users(role_id);

-- Sesiunile unui utilizator (deconectare la schimbarea parolei) și curățarea sesiunilor expirate.
CREATE INDEX IF NOT EXISTS idx_sessions_utilizator ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_expirare ON sessions(expires_at);
