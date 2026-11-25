# Tribuna: documentul de prezentare

Proiect pentru disciplina **Baze de date avansate**. Documentul se completează la fiecare etapă; secțiunile de mai jos acoperă etapele 0–3.

| Etapă | Cerință | Stare |
|---|---|---|
| 0. Tema | documentul: domeniul temei | realizată |
| 1. Modelare | minimum 6 tabele, relații, fixtures | realizată: 9 tabele |
| 2. CRUD | operații CRUD, descrierea paginilor | realizată |
| 3. Autentificare | autentificare, minimum 3 roluri | realizată: administrator, editor, cititor |
| 4. Performanță | indecși, load test | urmează |
| 5. Rapoarte | PDF, CSV sau Excel | urmează |
| 6. Susținere | prezentare finală | urmează |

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

Drepturile sunt verificate **pe server** (`require_login`, `require_role` și `can_edit_article` din `app.py`); interfața doar ascunde butoanele nepermise. O cerere fără sesiune primește `401`, iar una cu un rol nepotrivit primește `403`.

Reguli de siguranță pentru administrator: nu își poate șterge propriul cont, nu își poate scoate rolul de administrator și nu se poate dezactiva singur, ca aplicația să nu rămână fără administrator.

### Conturi demo

| Rol | Email | Parolă |
|---|---|---|
| administrator | `admin@demo.local` | `admin123` |
| editor | `editor@demo.local` | `editor123` |
| cititor | `cititor1@demo.local`, `cititor2@demo.local` | `cititor123` |

---

## Anexă: rularea proiectului

Proiectul are nevoie doar de Python 3.8+ (fără pachete suplimentare). Pe Windows se pornește cu `start-windows.bat`, iar pe macOS și Linux cu `python3 app.py`. Detalii în [README.md](README.md).

**Problema din etapa 2 și rezolvarea ei.** Prima versiune folosea funcții apărute în Python 3.9 (`Path.is_relative_to`, operatorul `|` pentru dicționare). Pe calculatoarele cu Python 3.8 serverul pornea, dar fiecare pagină dădea eroare. Codul a fost rescris compatibil cu Python 3.8. În plus, s-au adăugat scripturile de pornire, alegerea automată a unui port liber, deschiderea automată a browserului și un mesaj clar când `index.html` este deschis direct, fără server.
