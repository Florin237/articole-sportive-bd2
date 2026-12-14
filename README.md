# 🏟️ Tribuna: site de articole sportive

> Proiect pentru disciplina **Baze de date avansate**
> Student: **Florin** ([@Florin237](https://github.com/Florin237)) · Etape realizate: **toate (0–6)**

**Tribuna** este o publicație online de articole sportive: reportaje, analize și interviuri despre fotbal, tenis, baschet și sporturile de iarnă. Vizitatorii citesc articolele, cititorii cu cont comentează și reacționează, editorii scriu și publică articole, iar administratorul gestionează conturile și rolurile.

![Pagina principală](docs/capturi/pagina-principala.png)

📄 **Documentul de prezentare:** [DOCUMENTATIE.md](DOCUMENTATIE.md) &nbsp;·&nbsp; 🎤 **Ghidul demonstrației:** [DEMO.md](DEMO.md)

---

## 📋 Etapele proiectului

| | Etapă | Cerință | Ce s-a realizat |
|:-:|---|---|---|
| ✅ | **0. Tema** | documentul: domeniul temei | publicație online de articole sportive; utilizatori, nevoi și limitele primei versiuni ([detalii](DOCUMENTATIE.md#0-tema)) |
| ✅ | **1. Modelare** | minimum 6 tabele, relații, fixtures | **9 tabele** în [`schema.sql`](schema.sql), relații 1:N și M:N, chei unice și `CHECK`; date de test în [`fixtures.py`](fixtures.py) ([diagrama](DOCUMENTATIE.md#1-modelarea-datelor)) |
| ✅ | **2. CRUD** | operații CRUD, descrierea paginilor | creare, citire, modificare și ștergere pentru articole, categorii, comentarii și utilizatori; căutare și filtrare ([paginile](DOCUMENTATIE.md#2-crud-și-paginile-aplicației)) |
| ✅ | **3. Autentificare** | autentificare, minimum 3 roluri | login, creare cont, logout, parole hash-uite PBKDF2, sesiuni în baza de date; rolurile **administrator**, **editor**, **cititor** ([detalii](DOCUMENTATIE.md#3-autentificare-și-roluri)) |
| ✅ | **4. Performanță** | indecși, load test | **10 indecși** (pagina principală: 3,8 s → 0,2 ms pe 20.000 articole), paginare, conexiune comună; load test cu 50 de utilizatori simultani: ~600 cereri/s, 0 erori ([detalii](DOCUMENTATIE.md#4-performanță)) |
| ✅ | **5. Rapoarte** | PDF, CSV sau Excel | **5 rapoarte** SQL (JOIN, GROUP BY, agregări), fiecare descărcabil în **CSV, Excel și PDF**, din Panou editorial → Rapoarte ([detalii](DOCUMENTATIE.md#5-rapoarte)) |
| ✅ | **6. Susținere** | prezentare finală | slide-uri în [`prezentare/`](prezentare/) (HTML + [PDF](prezentare/Tribuna-prezentare.pdf)) și ghidul demonstrației în [DEMO.md](DEMO.md) ([detalii](DOCUMENTATIE.md#6-susținere)) |

---

## 🚀 Cum se pornește

Proiectul are nevoie doar de **Python 3.8 sau mai nou**. Folosește numai biblioteca standard Python (server web + SQLite), deci **nu trebuie instalat niciun pachet** și nu e nevoie de internet.

### 1. Instalează Python (doar dacă nu e deja instalat)

Descarcă Python de pe [python.org/downloads](https://www.python.org/downloads/). La instalare, pe Windows, **bifează „Add python.exe to PATH”** în primul ecran, înainte de „Install Now”.

### 2. Descarcă proiectul

Apasă butonul verde **Code** → **Download ZIP** și dezarhivează folderul. Alternativ:

```bash
git clone https://github.com/Florin237/articole-sportive-bd2.git
```

### 3. Pornește site-ul

| Sistem | Ce faci |
|---|---|
| **Windows** | dublu-click pe **`start-windows.bat`** |
| **macOS / Linux** | în terminal, în folderul proiectului: `python3 app.py` |
| din terminal, pe Windows | `py app.py` sau `python app.py` |

Browserul se deschide singur la **http://127.0.0.1:8765**. Dacă portul e ocupat, aplicația alege automat următorul port liber și îl afișează în fereastra neagră. Serverul se oprește cu **Ctrl+C** sau închizând fereastra.

> ⚠️ Nu deschide `static/index.html` direct, cu dublu-click. Site-ul are nevoie de serverul Python ca să citească baza de date.

La prima pornire se creează automat baza `data/sport_articles.sqlite3` și se încarcă datele de test. Pentru a reveni la datele inițiale: `python app.py --reset`.

---

## 👤 Conturi demo

| Rol | Email | Parolă | Ce poate face |
|---|---|---|---|
| 🛡️ **administrator** | `admin@demo.local` | `admin123` | tot ce poate editorul + editează orice articol, gestionează utilizatorii și rolurile |
| ✍️ **editor** | `editor@demo.local` | `editor123` | scrie articole și le editează pe ale lui, gestionează categoriile, moderează comentariile |
| 📖 **cititor** | `cititor1@demo.local` | `cititor123` | citește, comentează, reacționează, își editează comentariile |
| 📖 **cititor** | `cititor2@demo.local` | `cititor123` | la fel ca mai sus |

Fără cont (**vizitator**) se pot citi doar articolele publicate. Orice cont nou creat din site primește rolul **cititor**. Conturile demo apar și în fereastra de autentificare: un click completează formularul.

<table>
<tr>
<td width="50%"><img src="docs/capturi/autentificare.png" alt="Fereastra de autentificare"><br><sub>Autentificare cu conturile demo</sub></td>
<td width="50%"><img src="docs/capturi/utilizatori-roluri.png" alt="Utilizatori și roluri"><br><sub>Administratorul gestionează conturile și rolurile</sub></td>
</tr>
</table>

---

## 🗄️ Baza de date

Nouă tabele, cu chei primare, chei străine, chei unice și constrângeri `CHECK`:

`roles` · `users` · `sessions` · `categories` · `articles` · `tags` · `article_tags` · `comments` · `reactions`

- `roles` 1:N `users` · `users` 1:N `sessions`
- `categories` 1:N `articles` · `users` 1:N `articles`
- `articles` M:N `tags` (prin `article_tags`)
- `articles` 1:N `comments` / `reactions` · `users` 1:N `comments` / `reactions`

Diagrama entitate-relație completă este în [DOCUMENTATIE.md](DOCUMENTATIE.md#diagrama-entitate-relație). În aplicație, structura se vede și live în **Panou editorial → Modelul datelor**:

![Modelul datelor](docs/capturi/modelul-datelor.png)

---

## 🔐 Securitate

- parolele sunt salvate doar ca hash **PBKDF2-SHA256** cu sare aleatoare;
- sesiunea este un cookie `HttpOnly`, `SameSite=Strict`, valabil 8 ore; în tabelul `sessions` se salvează doar hash-ul SHA-256 al tokenului;
- drepturile fiecărui rol sunt verificate **pe server**, iar interfața doar ascunde butoanele nepermise;
- toate interogările SQL sunt parametrizate (protecție la SQL injection).

---

## ⚡ Performanță

Pe o bază de test cu 20.000 de articole și 200.000 de comentarii:

| Interogare | Fără indecși | Cu indecși |
|---|---:|---:|
| Pagina principală (ultimele 50 de articole) | 3,8 s | 0,2 ms |
| Utilizatori și roluri (cu nr. de articole și comentarii) | 30 s | 7 ms |
| Load test, 20 de utilizatori simultani | 0,6 cereri/s, 52% erori | 622 cereri/s, 0 erori |

```bash
python performanta/genereaza_date.py           # creează baza mare de test
python performanta/test_indecsi.py             # compară interogările fără / cu indecși
python performanta/load_test.py                # load test (adaugă --fara-indecsi pentru comparație)
```

Explicațiile complete sunt în [DOCUMENTATIE.md](DOCUMENTATIE.md#4-performanță).

---

## 📊 Rapoarte

În **Panou editorial → Rapoarte** (editor și administrator) se previzualizează și se descarcă 5 rapoarte: clasamentul articolelor, statistici pe categorii, activitatea autorilor, publicări pe luni și (doar administrator) utilizatori și activitate. Fiecare se descarcă în **CSV**, **Excel (.xlsx)** sau **PDF**, generate fără biblioteci externe.

![Rapoarte](docs/capturi/rapoarte.png)

Exemple de fișiere: [`docs/rapoarte-exemplu/`](docs/rapoarte-exemplu/).

---

## 🎤 Prezentarea finală

Deschide [`prezentare/prezentare.html`](prezentare/prezentare.html) în browser și apasă **P** pentru modul prezentare (← → pentru slide-uri). Varianta PDF: [`prezentare/Tribuna-prezentare.pdf`](prezentare/Tribuna-prezentare.pdf). Pașii demonstrației live sunt în [DEMO.md](DEMO.md).

---

## 📁 Structura proiectului

```
articole-sportive-bd2/
├── app.py               # serverul web, API-ul, autentificarea și verificarea rolurilor
├── schema.sql           # cele 9 tabele, cheile și constrângerile
├── fixtures.py          # datele de test (roluri, utilizatori, articole, comentarii...)
├── rapoarte.py          # etapa 5: rapoartele SQL și exportul în CSV, Excel și PDF
├── static/
│   ├── index.html       # paginile site-ului
│   ├── app.js           # logica din browser
│   └── styles.css       # aspectul
├── performanta/
│   ├── genereaza_date.py   # baza mare de test (20.000 articole, 200.000 comentarii)
│   ├── test_indecsi.py     # timpi + EXPLAIN QUERY PLAN, fără și cu indecși
│   ├── load_test.py        # utilizatori simultani: cereri/s, p50 / p95 / p99
│   └── rezultate-*.md      # rezultatele măsurătorilor
├── data/                # baza SQLite, creată local la prima pornire
├── docs/capturi/        # capturile de ecran din acest README
├── docs/rapoarte-exemplu/  # exemple de rapoarte exportate (PDF, Excel, CSV)
├── prezentare/          # slide-urile pentru susținere (HTML + PDF)
├── start-windows.bat    # pornire cu dublu-click pe Windows
├── start-mac-linux.sh   # pornire pe macOS / Linux
├── DOCUMENTATIE.md      # documentul de prezentare (etapele 0–6)
└── DEMO.md              # pașii pentru demonstrația la verificare
```

---

## 🛠️ Tehnologii

**Python 3** (`http.server`, `sqlite3`, `hashlib`), **SQLite**, **HTML / CSS / JavaScript**, fără biblioteci externe.
