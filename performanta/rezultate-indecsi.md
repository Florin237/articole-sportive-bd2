# Rezultate: interogări fără și cu indecși

Generat de `python performanta/test_indecsi.py` pe baza de test cu 2.004 utilizatori, 20.006 articole, 203.007 comentarii și 99.960 reacții. Timpul este mediana a 15 rulări (mai puține rulări pentru interogările de peste o secundă).

| Interogare | Fără indecși | Cu indecși | Mai rapid de |
|---|---:|---:|---:|
| Pagina principală: ultimele 50 de articole publicate, cu nr. de comentarii și reacții | 3.808,86 ms | 0,16 ms | **24130×** |
| Filtru pe categorie: ultimele 50 de articole din «Tenis» | 3.307,02 ms | 0,15 ms | **21695×** |
| Pagina articolului: comentariile vizibile, cele mai noi primele | 9,54 ms | 0,01 ms | **995×** |
| Utilizatori și roluri: fiecare cont cu numărul de articole și comentarii | 30.269,20 ms | 6,87 ms | **4405×** |
| Categorii, fiecare cu numărul de articole | 17,69 ms | 0,75 ms | **24×** |
| Verificarea sesiunii la fiecare cerere (cheie primară, avea deja index) | 0,00 ms | 0,00 ms | la fel |
| Căutare după un cuvânt frecvent («finala»), primele 50 de rezultate | 3.776,21 ms | 0,22 ms | **17018×** |
| Căutare după un cuvânt care nu apare («handbal»): LIKE '%...%' tot citește toate articolele | 10,15 ms | 26,67 ms | 0,4× (mai lent) |

## Planurile de execuție (EXPLAIN QUERY PLAN)

`SCAN` înseamnă că SQLite citește tot tabelul. `SEARCH ... USING INDEX` înseamnă că sare direct la rândurile căutate. `USE TEMP B-TREE FOR ORDER BY` înseamnă o sortare separată, care dispare când rândurile vin deja ordonate din index.

### Pagina principală: ultimele 50 de articole publicate, cu nr. de comentarii și reacții

Fără indecși:
```
SCAN a
SEARCH c USING INTEGER PRIMARY KEY (rowid=?)
SEARCH u USING INTEGER PRIMARY KEY (rowid=?)
CORRELATED SCALAR SUBQUERY 1
SCAN cm
CORRELATED SCALAR SUBQUERY 2
SEARCH r USING COVERING INDEX sqlite_autoindex_reactions_1 (ANY(user_id) AND article_id=?)
CORRELATED SCALAR SUBQUERY 3
SEARCH at USING COVERING INDEX sqlite_autoindex_article_tags_1 (article_id=?)
SEARCH t USING INTEGER PRIMARY KEY (rowid=?)
USE TEMP B-TREE FOR ORDER BY
```
Cu indecși:
```
SEARCH a USING INDEX idx_articles_status_data (status=?)
SEARCH u USING INTEGER PRIMARY KEY (rowid=?)
SEARCH c USING INTEGER PRIMARY KEY (rowid=?)
CORRELATED SCALAR SUBQUERY 1
SEARCH cm USING COVERING INDEX idx_comments_articol_status_data (article_id=? AND status=?)
CORRELATED SCALAR SUBQUERY 2
SEARCH r USING COVERING INDEX idx_reactions_articol (article_id=?)
CORRELATED SCALAR SUBQUERY 3
SEARCH at USING COVERING INDEX sqlite_autoindex_article_tags_1 (article_id=?)
SEARCH t USING INTEGER PRIMARY KEY (rowid=?)
```

### Filtru pe categorie: ultimele 50 de articole din «Tenis»

Fără indecși:
```
SEARCH c USING INTEGER PRIMARY KEY (rowid=?)
SCAN a
SEARCH u USING INTEGER PRIMARY KEY (rowid=?)
CORRELATED SCALAR SUBQUERY 1
SCAN cm
CORRELATED SCALAR SUBQUERY 2
SEARCH r USING COVERING INDEX sqlite_autoindex_reactions_1 (ANY(user_id) AND article_id=?)
CORRELATED SCALAR SUBQUERY 3
SEARCH at USING COVERING INDEX sqlite_autoindex_article_tags_1 (article_id=?)
SEARCH t USING INTEGER PRIMARY KEY (rowid=?)
USE TEMP B-TREE FOR ORDER BY
```
Cu indecși:
```
SEARCH c USING INTEGER PRIMARY KEY (rowid=?)
SEARCH a USING INDEX idx_articles_categorie_status_data (category_id=? AND status=?)
SEARCH u USING INTEGER PRIMARY KEY (rowid=?)
CORRELATED SCALAR SUBQUERY 1
SEARCH cm USING COVERING INDEX idx_comments_articol_status_data (article_id=? AND status=?)
CORRELATED SCALAR SUBQUERY 2
SEARCH r USING COVERING INDEX idx_reactions_articol (article_id=?)
CORRELATED SCALAR SUBQUERY 3
SEARCH at USING COVERING INDEX sqlite_autoindex_article_tags_1 (article_id=?)
SEARCH t USING INTEGER PRIMARY KEY (rowid=?)
```

### Pagina articolului: comentariile vizibile, cele mai noi primele

Fără indecși:
```
SCAN cm
SEARCH u USING INTEGER PRIMARY KEY (rowid=?)
USE TEMP B-TREE FOR ORDER BY
```
Cu indecși:
```
SEARCH cm USING INDEX idx_comments_articol_status_data (article_id=? AND status=?)
SEARCH u USING INTEGER PRIMARY KEY (rowid=?)
```

### Utilizatori și roluri: fiecare cont cu numărul de articole și comentarii

Fără indecși:
```
SCAN r
SCAN u
CORRELATED SCALAR SUBQUERY 1
SCAN a
CORRELATED SCALAR SUBQUERY 2
SCAN c
USE TEMP B-TREE FOR LAST TERM OF ORDER BY
```
Cu indecși:
```
SCAN r
SEARCH u USING INDEX idx_users_rol (role_id=?)
CORRELATED SCALAR SUBQUERY 1
SEARCH a USING COVERING INDEX idx_articles_autor (author_id=?)
CORRELATED SCALAR SUBQUERY 2
SEARCH c USING COVERING INDEX idx_comments_utilizator (user_id=?)
USE TEMP B-TREE FOR LAST TERM OF ORDER BY
```

### Categorii, fiecare cu numărul de articole

Fără indecși:
```
SCAN c
SCAN a LEFT-JOIN
USE TEMP B-TREE FOR ORDER BY
```
Cu indecși:
```
SCAN c
SEARCH a USING COVERING INDEX idx_articles_categorie_status_data (category_id=?) LEFT-JOIN
USE TEMP B-TREE FOR ORDER BY
```

### Verificarea sesiunii la fiecare cerere (cheie primară, avea deja index)

Fără indecși:
```
SEARCH s USING INDEX sqlite_autoindex_sessions_1 (session_id=?)
SEARCH u USING INTEGER PRIMARY KEY (rowid=?)
SEARCH r USING INTEGER PRIMARY KEY (rowid=?)
```
Cu indecși:
```
SEARCH s USING INDEX sqlite_autoindex_sessions_1 (session_id=?)
SEARCH u USING INTEGER PRIMARY KEY (rowid=?)
SEARCH r USING INTEGER PRIMARY KEY (rowid=?)
```

### Căutare după un cuvânt frecvent («finala»), primele 50 de rezultate

Fără indecși:
```
SCAN a
SEARCH c USING INTEGER PRIMARY KEY (rowid=?)
SEARCH u USING INTEGER PRIMARY KEY (rowid=?)
CORRELATED SCALAR SUBQUERY 1
SCAN cm
CORRELATED SCALAR SUBQUERY 2
SEARCH r USING COVERING INDEX sqlite_autoindex_reactions_1 (ANY(user_id) AND article_id=?)
CORRELATED SCALAR SUBQUERY 3
SEARCH at USING COVERING INDEX sqlite_autoindex_article_tags_1 (article_id=?)
SEARCH t USING INTEGER PRIMARY KEY (rowid=?)
USE TEMP B-TREE FOR ORDER BY
```
Cu indecși:
```
SEARCH a USING INDEX idx_articles_status_data (status=?)
SEARCH u USING INTEGER PRIMARY KEY (rowid=?)
SEARCH c USING INTEGER PRIMARY KEY (rowid=?)
CORRELATED SCALAR SUBQUERY 1
SEARCH cm USING COVERING INDEX idx_comments_articol_status_data (article_id=? AND status=?)
CORRELATED SCALAR SUBQUERY 2
SEARCH r USING COVERING INDEX idx_reactions_articol (article_id=?)
CORRELATED SCALAR SUBQUERY 3
SEARCH at USING COVERING INDEX sqlite_autoindex_article_tags_1 (article_id=?)
SEARCH t USING INTEGER PRIMARY KEY (rowid=?)
```

### Căutare după un cuvânt care nu apare («handbal»): LIKE '%...%' tot citește toate articolele

Fără indecși:
```
SCAN a
SEARCH c USING INTEGER PRIMARY KEY (rowid=?)
SEARCH u USING INTEGER PRIMARY KEY (rowid=?)
CORRELATED SCALAR SUBQUERY 1
SCAN cm
CORRELATED SCALAR SUBQUERY 2
SEARCH r USING COVERING INDEX sqlite_autoindex_reactions_1 (ANY(user_id) AND article_id=?)
CORRELATED SCALAR SUBQUERY 3
SEARCH at USING COVERING INDEX sqlite_autoindex_article_tags_1 (article_id=?)
SEARCH t USING INTEGER PRIMARY KEY (rowid=?)
USE TEMP B-TREE FOR ORDER BY
```
Cu indecși:
```
SEARCH a USING INDEX idx_articles_status_data (status=?)
SEARCH u USING INTEGER PRIMARY KEY (rowid=?)
SEARCH c USING INTEGER PRIMARY KEY (rowid=?)
CORRELATED SCALAR SUBQUERY 1
SEARCH cm USING COVERING INDEX idx_comments_articol_status_data (article_id=? AND status=?)
CORRELATED SCALAR SUBQUERY 2
SEARCH r USING COVERING INDEX idx_reactions_articol (article_id=?)
CORRELATED SCALAR SUBQUERY 3
SEARCH at USING COVERING INDEX sqlite_autoindex_article_tags_1 (article_id=?)
SEARCH t USING INTEGER PRIMARY KEY (rowid=?)
```

## Indecșii testați

```sql
CREATE INDEX idx_article_tags_eticheta ON article_tags(tag_id);
CREATE INDEX idx_articles_autor ON articles(author_id);
CREATE INDEX idx_articles_categorie_status_data
    ON articles(category_id, status, COALESCE(published_at, created_at) DESC);
CREATE INDEX idx_articles_status_data
    ON articles(status, COALESCE(published_at, created_at) DESC);
CREATE INDEX idx_comments_articol_status_data
    ON comments(article_id, status, created_at DESC);
CREATE INDEX idx_comments_utilizator ON comments(user_id);
CREATE INDEX idx_reactions_articol ON reactions(article_id);
CREATE INDEX idx_sessions_expirare ON sessions(expires_at);
CREATE INDEX idx_sessions_utilizator ON sessions(user_id);
CREATE INDEX idx_users_rol ON users(role_id);
```
