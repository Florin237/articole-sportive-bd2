# Tribuna: documentul de prezentare

Proiect pentru disciplina **Baze de date avansate**. Documentul se completează la fiecare etapă; secțiunile de mai jos acoperă toate etapele, 0–6.

| Etapă | Cerință | Stare |
|---|---|---|
| 0. Tema | documentul: domeniul temei | realizată |
| 1. Modelare | minimum 6 tabele, relații, fixtures | realizată: 9 tabele |
| 2. CRUD | operații CRUD, descrierea paginilor | realizată |
| 3. Autentificare | autentificare, minimum 3 roluri | realizată: administrator, editor, cititor |
| 4. Performanță | indecși, load test | realizată: 10 indecși, load test cu până la 50 de utilizatori simultani |
| 5. Rapoarte | PDF, CSV sau Excel | realizată: 5 rapoarte, fiecare exportabil în CSV, Excel și PDF |
| 6. Susținere | prezentare finală | realizată: slide-uri (HTML și PDF) și ghidul demonstrației |

---

## 0. Tema

**Tribuna** este o publicație online de articole sportive: reportaje, analize și interviuri despre fotbal, tenis, baschet și sporturile de iarnă.

**Problema rezolvată.** O redacție mică are nevoie de un loc în care să scrie, să organizeze și să publice articole, iar cititorii trebuie să le poată găsi ușor după sport și subiect și să discute pe marginea lor.

**Utilizatori:**

- **vizitatorul** neautentificat citește articolele publicate, caută și filtrează după categorie;
- **cititorul** are cont, comentează și reacționează la articole;
- **editorul** scrie articole (ciorne sau publicate), le etichetează, gestionează categoriile și moderează comentariile;
- **administratorul** are toate drepturile editorului, poate modifica orice articol și gestionează conturile și rolurile.

**Ce rămâne în afara primei versiuni:** rezultate live, clasamente și calendare de competiții.

---

## 1. Modelarea datelor

Baza de date este SQLite, definită în [`schema.sql`](schema.sql). Cheile străine sunt activate (`PRAGMA foreign_keys = ON`) la fiecare conexiune.

### Diagrama entitate-relație

```mermaid
erDiagram
        roles ||--o{ users : "are"
        users ||--o{ sessions : "se autentifică"
        users ||--o{ articles : "scrie"
        categories ||--o{ articles : "clasifică"
        articles ||--o{ article_tags : "are"
        tags ||--o{ article_tags : "apare in"
        articles ||--o{ comments : "primește"
        users ||--o{ comments : "scrie"
        articles ||--o{ reactions : "primește"
        users ||--o{ reactions : "oferă"
        roles {
        int role_id PK
        text name UK
        text description
    }
        users {
        int user_id PK
        int role_id FK
        text display_name
        text email UK
        text password_hash
        int is_active
    }
        sessions {
        text session_id PK
        int user_id FK
        text created_at
        text expires_at
    }
        categories {
        int category_id PK
        text name UK
        text description
    }
        articles {
        int article_id PK
        int author_id FK
        int category_id FK
        text title
        text slug UK
        text summary
        text content
        text status
        text created_at
        text published_at
    }
        tags {
        int tag_id PK
        text name UK
    }
        article_tags {
        int article_id PK
        int tag_id PK
    }
        comments {
        int comment_id PK
        int article_id FK
        int user_id FK
        text body
        text status
        text created_at
    }
        reactions {
        int reaction_id PK
        int article_id FK
        int user_id FK
        text kind
        text created_at
    }
```

### Tabelele

| Tabel | Rol | Chei și constrângeri |
|---|---|---|
| `roles` | rolurile aplicației | `name` UNIQUE |
| `users` | conturile | FK `role_id` → `roles` (RESTRICT), `email` UNIQUE, `is_active` CHECK 0/1 |
| `sessions` | sesiunile de autentificare (etapa 3) | FK `user_id` → `users` (CASCADE) |
| `categories` | sporturile / secțiunile | `name` UNIQUE, fără diferență între litere mari și mici |
| `articles` | articolele | FK `author_id` → `users`, FK `category_id` → `categories` (RESTRICT), `slug` UNIQUE, `status` CHECK `draft`/`published` |
| `tags` | etichetele | `name` UNIQUE |
| `article_tags` | legătura M:N articole–etichete | PK compus `(article_id, tag_id)`, ambele FK cu CASCADE |
| `comments` | comentariile | FK `article_id` (CASCADE), FK `user_id` (RESTRICT), `status` CHECK |
| `reactions` | aprecierile | FK-uri ca la comentarii, UNIQUE `(user_id, article_id, kind)` |

### Relații

- `roles` 1:N `users`, `users` 1:N `sessions`
- `users` 1:N `articles`, `categories` 1:N `articles`
- `articles` M:N `tags` prin `article_tags`
- `articles` 1:N `comments` / `reactions`, `users` 1:N `comments` / `reactions`

**Alegerea acțiunilor la ștergere.** Ștergerea unui articol șterge în cascadă comentariile, reacțiile și legăturile cu etichetele lui. O categorie sau un utilizator care are articole nu poate fi șters (`RESTRICT`), ca să nu rămână conținut fără autor sau fără categorie; pentru utilizatori, soluția este dezactivarea contului.

### Fixtures (date de test)

Fișierul [`fixtures.py`](fixtures.py) se încarcă automat la prima pornire (sau cu `python app.py --reset`):

- 3 roluri și 4 utilizatori (1 administrator, 1 editor, 2 cititori), cu parole hash-uite;
- 4 categorii, 6 etichete;
- 6 articole (4 publicate, 2 ciorne) cu etichete;
- 4 comentarii și 5 reacții.

---

## 2. CRUD și paginile aplicației

### Operațiile CRUD

| Entitate | Create | Read | Update | Delete |
|---|---|---|---|---|
| Articole | `POST /api/articles` | `GET /api/articles`, `GET /api/articles/{id}` | `PUT /api/articles/{id}` | `DELETE /api/articles/{id}` |
| Categorii | `POST /api/categories` | `GET /api/categories` | `PUT /api/categories/{id}` | `DELETE /api/categories/{id}` |
| Comentarii | `POST /api/articles/{id}/comments` | în detaliul articolului | `PUT /api/comments/{id}` | `DELETE /api/comments/{id}` |
| Reacții | `POST /api/articles/{id}/reactions` (comută) | contorul din articol | – | același apel retrage reacția |
| Etichete | create la salvarea articolului | afișate pe carduri | înlocuite la editarea articolului | legăturile se șterg cu articolul |
| Utilizatori | `POST /api/users`, `POST /api/auth/register` | `GET /api/users` | `PUT /api/users/{id}` | `DELETE /api/users/{id}` |

Toate interogările folosesc parametri (`?`), deci valorile introduse de utilizator nu sunt lipite în SQL. Lista de articole se obține cu un `JOIN` între `articles`, `categories` și `users`, plus subinterogări pentru numărul de comentarii și reacții și `GROUP_CONCAT` pentru etichete.

### Paginile

| Pagină | Cine o vede | Ce conține |
|---|---|---|
| **Noutăți** (pagina principală) | toată lumea | articolele publicate, căutare după text, filtrare după categorie, scurtături Fotbal / Tenis / Baschet |
| **Detaliul articolului** (fereastră) | toată lumea | textul complet, etichetele, reacțiile și discuția; comentariile și aprecierile cer autentificare |
| **Autentificare / Creează cont** (fereastră) | vizitatori | formular de login, înregistrare ca cititor, lista conturilor demo |
| **Panou editorial** | editor, administrator | intrările spre Articole, Categorii, Modelul datelor și (doar administrator) Utilizatori |
| **Articolele redacției** | editor, administrator | toate articolele, inclusiv ciornele; Articol nou, Editează, Șterge |
| **Categorii sportive** | editor, administrator | lista categoriilor cu numărul de articole; adăugare, editare, ștergere |
| **Modelul datelor** | editor, administrator | cele 9 tabele, cheile, relațiile și numărul de rânduri din fiecare tabel |
| **Rapoarte** | editor, administrator | 5 rapoarte cu previzualizare și descărcare în CSV, Excel și PDF (raportul de utilizatori doar pentru administrator) |
| **Utilizatori și roluri** | administrator | tabelul conturilor; creare, schimbare de rol, dezactivare, resetare parolă, ștergere |

---

## 3. Autentificare și roluri

### Cum funcționează

1. **Înregistrare.** `POST /api/auth/register` creează un cont cu rolul `cititor`. Emailul trebuie să fie unic, iar parola are minimum 6 caractere.
2. **Parole.** Parola nu se salvează niciodată în clar. Coloana `users.password_hash` conține `pbkdf2_sha256$iterații$sare$hash` (PBKDF2-HMAC-SHA256, 200.000 de iterații, sare aleatoare de 16 octeți). La login, hash-ul se recalculează și se compară în timp constant.
3. **Sesiuni.** După un login reușit se generează un token aleator. Browserul îl primește într-un cookie `HttpOnly`, `SameSite=Strict`, valabil 8 ore. În tabelul `sessions` se salvează doar hash-ul SHA-256 al tokenului, împreună cu `user_id` și `expires_at`.
4. **Identificarea utilizatorului.** La fiecare cerere, serverul caută hash-ul tokenului în `sessions` și face `JOIN` cu `users` și `roles`, cu condițiile `expires_at > acum` și `is_active = 1`. Astfel, o schimbare de rol are efect imediat, iar un cont dezactivat pierde imediat accesul.
5. **Logout.** `POST /api/auth/logout` șterge rândul din `sessions` și cookie-ul.
6. **Protecție suplimentară.** Cererile care modifică date trebuie trimise ca JSON, iar cookie-ul este `SameSite=Strict`, ceea ce blochează cererile trimise de alte site-uri (CSRF).

### Rolurile și drepturile

| Acțiune | vizitator | cititor | editor | administrator |
|---|:---:|:---:|:---:|:---:|
| Citește articolele publicate | ✓ | ✓ | ✓ | ✓ |
| Comentează, reacționează, își editează comentariile | | ✓ | ✓ | ✓ |
| Vede ciornele și panoul editorial | | | ✓ | ✓ |
| Creează articole, gestionează categoriile | | | ✓ | ✓ |
| Editează și șterge articole | | | doar ale lui | toate |
| Șterge comentariile altora (moderare) | | | ✓ | ✓ |
| Gestionează utilizatorii și rolurile | | | | ✓ |
| Vede și descarcă rapoartele (etapa 5) | | | ✓ (fără raportul de utilizatori) | ✓ |

Drepturile sunt verificate **pe server** (`require_login`, `require_role` și `can_edit_article` din `app.py`); interfața doar ascunde butoanele nepermise. O cerere fără sesiune primește `401`, iar una cu un rol nepotrivit primește `403`.

Reguli de siguranță pentru administrator: nu își poate șterge propriul cont, nu își poate scoate rolul de administrator și nu se poate dezactiva singur, ca aplicația să nu rămână fără administrator.

### Conturi demo

| Rol | Email | Parolă |
|---|---|---|
| administrator | `admin@demo.local` | `admin123` |
| editor | `editor@demo.local` | `editor123` |
| cititor | `cititor1@demo.local`, `cititor2@demo.local` | `cititor123` |

## 4. Performanță

Cerința etapei: **indecși** și **load test**. Toate scripturile sunt în folderul [`performanta/`](performanta/) și folosesc doar biblioteca standard Python.

### Baza de test

Cu datele demonstrative (6 articole) orice interogare durează sub o milisecundă, cu sau fără indecși, deci nu se poate măsura nimic. Scriptul `performanta/genereaza_date.py` creează o bază separată, `data/performanta.sqlite3` (aproximativ 70 MB), cu:

| Tabel | Rânduri |
|---|---:|
| `users` | 2.004 |
| `articles` | 20.006 (90% publicate) |
| `article_tags` | ~30.000 |
| `comments` | ~200.000 |
| `reactions` | ~100.000 |

Datele sunt aleatoare, dar reproductibile (același `--seed` dă aceleași date). Baza obișnuită a site-ului nu este atinsă.

### Indecșii adăugați

SQLite creează automat un index doar pentru `PRIMARY KEY` și `UNIQUE`. **Cheile străine nu primesc index automat**, așa că, înainte de etapa 4, orice căutare după `article_id` în `comments`, de exemplu, citea tot tabelul. Am adăugat 10 indecși la finalul fișierului [`schema.sql`](schema.sql):

| Index | Coloane | Pentru ce interogare |
|---|---|---|
| `idx_articles_status_data` | `status`, `COALESCE(published_at, created_at) DESC` | pagina principală: articolele publicate, cele mai noi primele |
| `idx_articles_categorie_status_data` | `category_id`, `status`, data | filtrul pe categorie |
| `idx_articles_autor` | `author_id` | numărul de articole al fiecărui utilizator; `ON DELETE RESTRICT` |
| `idx_comments_articol_status_data` | `article_id`, `status`, `created_at DESC` | numărul de comentarii vizibile și lista din pagina articolului |
| `idx_comments_utilizator` | `user_id` | numărul de comentarii al fiecărui utilizator; `ON DELETE RESTRICT` |
| `idx_reactions_articol` | `article_id` | numărul de reacții al fiecărui articol |
| `idx_article_tags_eticheta` | `tag_id` | articolele unei etichete; ștergerea în cascadă a unei etichete |
| `idx_users_rol` | `role_id` | utilizatorii unui rol |
| `idx_sessions_utilizator` | `user_id` | închiderea sesiunilor la schimbarea parolei |
| `idx_sessions_expirare` | `expires_at` | ștergerea sesiunilor expirate |

Câteva alegeri explicate:

- **Index compus și ordinea coloanelor.** În `idx_comments_articol_status_data`, prima coloană este `article_id` (filtrul cu `=`), apoi `status` (tot `=`), apoi `created_at` (sortarea). Așa SQLite găsește direct comentariile vizibile ale unui articol, deja în ordinea dorită, și nu mai sortează.
- **Index pe expresie.** Lista sortează după `COALESCE(published_at, created_at)`. Un index pe `published_at` simplu nu ar fi ajutat la sortare, așa că indexul conține exact aceeași expresie.
- **Index acoperitor (covering).** Pentru `COUNT(*)` al comentariilor vizibile, toate coloanele necesare sunt în index, deci SQLite nu mai citește deloc tabelul `comments` (în plan apare `USING COVERING INDEX`).
- **Un index existent care nu ajuta.** `reactions` avea deja `UNIQUE (user_id, article_id, kind)`, dar un index compus ajută doar dacă interogarea filtrează după **prima** coloană. Numărarea reacțiilor unui articol filtrează după `article_id`, deci avea nevoie de `idx_reactions_articol`.
- **Unde nu am pus index.** `sessions.session_id`, `users.email`, `articles.slug`, `categories.name` și `tags.name` au deja index prin `PRIMARY KEY` / `UNIQUE`. Pentru coloane cu foarte puține valori (de ex. `comments.status`, doar 2 valori) un index separat nu ar ajuta; `status` apare doar ca a doua coloană într-un index compus.

Indecșii au și un cost: ocupă spațiu și fiecare `INSERT` / `UPDATE` / `DELETE` trebuie să îi actualizeze. Într-un site de articole se citește mult mai des decât se scrie, deci câștigul e mult mai mare decât costul (în load test, adăugarea unui comentariu durează la fel ca o citire).

Indecșii sunt scriși cu `CREATE INDEX IF NOT EXISTS`, deci o bază creată în etapele anterioare îi primește automat la următoarea pornire. După pornire, aplicația rulează `PRAGMA optimize`, care actualizează statisticile folosite de planificatorul de interogări.

### Măsurători: fără și cu indecși

Scriptul `performanta/test_indecsi.py` rulează aceleași interogări ca `app.py`, o dată după ce șterge cei 10 indecși și o dată cu ei, și salvează timpii și planurile de execuție (`EXPLAIN QUERY PLAN`) în [`performanta/rezultate-indecsi.md`](performanta/rezultate-indecsi.md).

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

Cum se citește un plan de execuție (exemplu: pagina principală):

```
Fără indecși                                     Cu indecși
SCAN a                                           SEARCH a USING INDEX idx_articles_status_data (status=?)
CORRELATED SCALAR SUBQUERY 1                     CORRELATED SCALAR SUBQUERY 1
SCAN cm                                          SEARCH cm USING COVERING INDEX idx_comments_articol_status_data (article_id=? AND status=?)
USE TEMP B-TREE FOR ORDER BY                     (lipsește: rândurile vin deja sortate din index)
```

- `SCAN` = citește tot tabelul; `SEARCH ... USING INDEX` = sare direct la rândurile căutate.
- Fără indecși, ca să sorteze după dată SQLite trebuie să calculeze rândul complet pentru **toate** cele ~18.000 de articole publicate, inclusiv numărul de comentarii (o parcurgere a celor 200.000 de comentarii pentru fiecare articol), și abia apoi păstrează primele 50. Cu indexul, citește articolele direct în ordinea datei și se oprește după 50.
- **Limita indecșilor: căutarea text.** `LIKE '%cuvânt%'` (cu `%` la început) nu poate folosi un index B-tree. Când cuvântul e frecvent, căutarea e rapidă pentru că se oprește după primele 50 de rezultate, găsite în ordinea indexului. Când cuvântul nu apare deloc, trebuie verificate toate articolele, iar parcurgerea prin index e chiar puțin mai lentă decât citirea directă a tabelului. Soluția potrivită ar fi un index de text (`FTS5` în SQLite), propus ca îmbunătățire viitoare.

### Alte optimizări în aplicație

| Problemă găsită | Ce s-a schimbat |
|---|---|
| Lista de articole întorcea **toate** articolele, cu textul complet | paginare: `GET /api/articles?limit=50&offset=0` (implicit 50, maxim 200); lista trimite doar rezumatul, textul complet vine doar în pagina articolului |
| La fiecare cerere se deschidea o conexiune nouă la baza de date, cu cache-ul gol | o singură conexiune, păstrată deschisă |
| Cu mai mulți utilizatori simultani, debitul **scădea** (vezi mai jos) | cererile folosesc conexiunea pe rând (`DB_LOCK`) |
| Serverul accepta doar 5 conexiuni în așteptare; la 50 de utilizatori, restul primeau „connection reset” | coada serverului mărită la 128 |
| O scriere putea bloca o citire | modul `WAL` al SQLite (citirile merg în paralel cu o scriere) și `busy_timeout` de 5 s |

**De ce rularea pe rând e mai rapidă.** Primul load test a arătat ceva neașteptat: cu 1 utilizator serverul răspundea la ~430 de cereri pe secundă, dar cu 20 de utilizatori simultani doar la ~99, cu un timp de răspuns p95 de 374 ms. Am măsurat separat fiecare parte a cererii: interogarea care dura 3 ms singură ajungea la ~100 ms când rulau 10 fire de execuție deodată. Python execută un singur fir odată (GIL), iar firele care rulează interogări SQLite își cedează și își cer înapoi controlul la fiecare rând, așa că își pierd timpul așteptându-se unele pe altele. SQLite oricum acceptă un singur scriitor odată. Rulând cererile către baza de date pe rând, printr-o singură conexiune, debitul a crescut de ~6 ori. Citirea corpului cererii și trimiterea răspunsului rămân în afara blocării, ca un client lent să nu țină baza ocupată.

### Load test

Scriptul `performanta/load_test.py` pornește serverul pe baza de test și simulează utilizatori simultani. Fiecare utilizator virtual se autentifică, apoi, cât durează testul, face cereri ca un cititor real:

| Acțiune | Pondere | Cerere |
|---|---:|---|
| pagina principală | 35% | `GET /api/articles` |
| pagina unui articol | 25% | `GET /api/articles/{id}` |
| filtru pe categorie | 20% | `GET /api/articles?category={id}` |
| căutare | 10% | `GET /api/articles?q=...` |
| lista de categorii | 5% | `GET /api/categories` |
| adaugă un comentariu (scriere) | 5% | `POST /api/articles/{id}/comments` |

Pentru fiecare tip de cerere se raportează numărul de cereri, erorile, timpul mediu și percentilele **p50 / p95 / p99** (p95 = 95% dintre cereri au fost mai rapide decât această valoare; arată ce simt utilizatorii cei mai „ghinioniști”, pe care media îi ascunde). Rezultatele complete: [`performanta/rezultate-load-test.md`](performanta/rezultate-load-test.md).

Rezumat (20 de secunde pe rulare, clientul și serverul pe același calculator cu 4 nuclee):

| Varianta | Utilizatori simultani | Cereri/secundă | Erori | p50 | p95 |
|---|---:|---:|---:|---:|---:|
| **fără indecși** | 20 | 0,6 | 52% (timeout 30 s) | 30 s | 31 s |
| cu indecși, înainte de optimizările din aplicație* | 20 | 99 | 0 | 244 ms | 374 ms |
| **cu indecși + optimizări (varianta finală)** | 20 | **622** | 0 | 32 ms | 40 ms |
| **cu indecși + optimizări (varianta finală)** | 50 | **580** | 0 | 86 ms | 101 ms |

\* măsurat în timpul lucrului, înainte de introducerea conexiunii comune; nu mai poate fi reprodus cu scriptul din versiunea finală.

Concluzii:

- **Fără indecși site-ul nu face față**: fiecare încărcare a paginii principale durează câteva secunde, cererile se adună la coadă și jumătate dintre ele depășesc limita de 30 de secunde. Cu indecși, aceeași încărcare are 0 erori.
- **Debitul rămâne constant** (~600 de cereri/s) de la 20 la 50 de utilizatori; crește doar timpul de așteptare, proporțional cu numărul de utilizatori. Asta arată că limita este acum procesorul (Python), nu baza de date.
- Testul rulează clientul și serverul pe același calculator, deci cifrele absolute depind de calculator; comparația fără/cu indecși și înainte/după optimizări este ce contează.

### Cum se reproduc măsurătorile

```bash
python performanta/genereaza_date.py                  # ~10 s, creează data/performanta.sqlite3
python performanta/test_indecsi.py                    # ~3 min (interogările fără indecși sunt lente)
python performanta/load_test.py                       # 20 utilizatori, 20 s, cu indecși
python performanta/load_test.py --fara-indecsi        # același test, fără indecși
python performanta/load_test.py --utilizatori 50
```

Site-ul se poate porni și pe baza mare, ca să se vadă în browser: `python app.py --db data/performanta.sqlite3` (conturi `test1@perf.local` … `test2000@perf.local`, parola `parola123`, plus conturile demo obișnuite).

---

## 5. Rapoarte

Cerința etapei: **rapoarte în PDF, CSV sau Excel**. Aplicația oferă toate cele trei formate, pentru cinci rapoarte. Codul este în [`rapoarte.py`](rapoarte.py), iar pagina din site este **Panou editorial → Rapoarte**.

![Pagina Rapoarte](docs/capturi/rapoarte.png)

### Rapoartele

| Raport | Ce arată | Ce folosește din SQL | Cine îl vede |
|---|---|---|---|
| **Clasamentul articolelor** | toate articolele, cu autorul, categoria, etichetele, comentariile vizibile și reacțiile, ordonate după reacții | `JOIN` pe 3 tabele, subinterogări corelate `COUNT(*)`, `GROUP_CONCAT` | editor, administrator |
| **Statistici pe categorii** | articole publicate și ciorne, comentarii, reacții, ultima publicare, pe categorie + rândul TOTAL | `LEFT JOIN` (apar și categoriile fără articole), subinterogări cu `GROUP BY`, `SUM`, `MAX`, `COALESCE` | editor, administrator |
| **Activitatea autorilor** | pentru fiecare autor: publicate, ciorne, comentarii și reacții primite, media de reacții pe articol | `GROUP BY` pe utilizator, `SUM(CASE ...)`, `NULLIF` (fără împărțire la zero), `ROUND` | editor, administrator |
| **Publicări pe luni** | articolele publicate în fiecare lună, cu comentariile și reacțiile lor | `strftime('%Y-%m', ...)` și `GROUP BY` pe lună | editor, administrator |
| **Utilizatori și activitate** | toate conturile, cu rolul, starea, articolele, comentariile, reacțiile și sesiunile active | 4 subinterogări corelate, sesiuni filtrate după `expires_at` | doar administrator |

Exemplu, raportul pe categorii:

```sql
SELECT c.name AS categorie,
       COALESCE(SUM(a.status = 'published'), 0) AS publicate,
       COALESCE(SUM(a.status = 'draft'), 0)     AS ciorne,
       COALESCE(SUM(cc.n), 0)                   AS comentarii,
       COALESCE(SUM(rr.n), 0)                   AS reactii,
       COALESCE(substr(MAX(a.published_at), 1, 10), '') AS ultima
FROM categories c
LEFT JOIN articles a ON a.category_id = c.category_id
LEFT JOIN (SELECT article_id, COUNT(*) AS n FROM comments WHERE status = 'visible' GROUP BY article_id) cc
       ON cc.article_id = a.article_id
LEFT JOIN (SELECT article_id, COUNT(*) AS n FROM reactions GROUP BY article_id) rr
       ON rr.article_id = a.article_id
GROUP BY c.category_id
ORDER BY publicate DESC, c.name;
```

Comentariile și reacțiile se numără întâi pe articol, în subinterogări, și abia apoi se adună pe categorie. Dacă s-ar face direct `JOIN` cu ambele tabele, fiecare comentariu s-ar înmulți cu fiecare reacție a aceluiași articol și sumele ar ieși greșite. Subinterogările folosesc indecșii din etapa 4 (`idx_comments_articol_status_data`, `idx_reactions_articol`).

### Formatele de export

Toate cele trei formate sunt generate doar cu biblioteca standard Python, deci nu trebuie instalat nimic:

| Format | Cum se generează | Detalii |
|---|---|---|
| **CSV** | modulul `csv` | UTF-8 cu BOM (diacriticele apar corect în Excel), separator `;` ca în setările românești, zecimale cu virgulă, rândul TOTAL la final |
| **Excel (.xlsx)** | un fișier `.xlsx` este o arhivă ZIP cu fișiere XML (standardul Office Open XML), scrisă cu `zipfile` | titlu, antet colorat și înghețat, filtre pe coloane, numere salvate ca numere, rândul TOTAL cu formule `=SUM(...)` |
| **PDF** | documentul PDF este scris direct: pagini, text, dreptunghiuri, fontul standard Helvetica | A4 peisaj, antet pe fiecare pagină, rânduri alternante, „Pagina X din Y”, textul prea lung se scurtează cu „...”; maximum 2.000 de rânduri (CSV și Excel le conțin pe toate) |

![Raport PDF](docs/capturi/raport-pdf.png)

Exemple de fișiere generate: [`docs/rapoarte-exemplu/`](docs/rapoarte-exemplu/).

### Rute și drepturi

| Rută | Ce întoarce |
|---|---|
| `GET /api/reports` | lista rapoartelor la care are acces rolul curent |
| `GET /api/reports/{raport}` | previzualizarea (primele 100 de rânduri, numărul total și rândul TOTAL), ca JSON |
| `GET /api/reports/{raport}.csv` / `.xlsx` / `.pdf` | fișierul, descărcat cu numele `tribuna-{raport}-{data}.{format}` |

Verificarea se face pe server: un vizitator primește `401`, un cititor `403`, iar editorul primește `403` la raportul de utilizatori, care conține emailuri. Antetul fiecărui fișier arată cine l-a generat și când.

**Performanță.** Pe baza de test din etapa 4 (20.000 de articole, 200.000 de comentarii), cel mai mare raport (clasamentul celor 20.000 de articole) se generează în 0,2 s (CSV), 0,6 s (Excel) și 0,3 s (PDF). Rapoartele agregate durează sub 0,1 s.

---

## 6. Susținere

Materialele pentru prezentarea finală sunt în folderul [`prezentare/`](prezentare/):

- [`prezentare/prezentare.html`](prezentare/prezentare.html): 12 slide-uri, se deschid în orice browser, fără internet. Tasta **P** pornește modul prezentare pe tot ecranul (săgețile ← → schimbă slide-ul, **Esc** iese);
- [`prezentare/Tribuna-prezentare.pdf`](prezentare/Tribuna-prezentare.pdf): aceleași slide-uri în PDF, ca rezervă;
- [`DEMO.md`](DEMO.md): pașii demonstrației live pentru fiecare etapă și planul susținerii (aproximativ 10 minute).

Structura prezentării: tema → modelul de date → CRUD → autentificare și roluri → performanță → rapoarte → arhitectură → demonstrație live → concluzii și îmbunătățiri viitoare (căutare cu `FTS5`, PostgreSQL pentru mai mulți scriitori simultani, rapoarte cu filtre pe perioadă).

---

## Anexă: rularea proiectului

Proiectul are nevoie doar de Python 3.8+ (fără pachete suplimentare). Pe Windows se pornește cu `start-windows.bat`, iar pe macOS și Linux cu `python3 app.py`. Detalii în [README.md](README.md).

**Problema din etapa 2 și rezolvarea ei.** Prima versiune folosea funcții apărute în Python 3.9 (`Path.is_relative_to`, operatorul `|` pentru dicționare). Pe calculatoarele cu Python 3.8 serverul pornea, dar fiecare pagină dădea eroare. Codul a fost rescris compatibil cu Python 3.8. În plus, s-au adăugat scripturile de pornire, alegerea automată a unui port liber, deschiderea automată a browserului și un mesaj clar când `index.html` este deschis direct, fără server.
