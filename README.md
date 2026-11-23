# Tribuna

**Tribuna** este o publicație online pentru articole sportive, realizată pentru disciplina **Baze de date 2**. Pagina publică prezintă articolele ca pe un site editorial obișnuit; panoul redacției oferă administrarea conținutului și acces la modelul relațional.

## Pornire

Ai nevoie de Python 3.10 sau mai nou. Aplicația folosește numai biblioteca standard Python, deci nu trebuie instalate pachete suplimentare.

1. Descarcă sau clonează repository-ul.
2. Deschide un terminal în folderul proiectului.
3. Rulează `python app.py`.
4. Deschide `http://127.0.0.1:8765` în browser.

La prima pornire, aplicația creează automat baza `data/sport_articles.sqlite3` și încarcă datele demonstrative. Baza rămâne locală și nu este urcată în GitHub.

## Ce se poate demonstra

- **Tema:** platformă editorială pentru articole sportive, cu categorii, etichete și discuții ale cititorilor.
- **Modelare:** opt tabele relaționale sunt definite în `schema.sql`: `roles`, `users`, `categories`, `articles`, `tags`, `article_tags`, `comments`, `reactions`.
- **CRUD:** din interfață poți crea, citi, modifica și șterge articole, categorii și comentarii. Poți filtra articolele, adăuga etichete și reacții.
- **Date de test:** aplicația pornește cu utilizatori demonstrativi, patru categorii, șase articole și conținut asociat.

Pagina publică afișează articolele publicate. Ciornele și instrumentele de administrare sunt în **Panou editorial**.

Vezi [DEMO.md](DEMO.md) pentru pașii exacți ai prezentării.

## Structură

- `app.py` — server local și API pentru interfață.
- `schema.sql` — definițiile tabelelor, cheilor și constrângerilor.
- `static/` — paginile, stilurile și comportamentul din browser.
- `data/` — baza SQLite creată local la prima pornire.

## Etapa curentă

Autentificarea și aplicarea reală a celor trei roluri urmează în etapa următoare. În acest prototip, funcțiile editoriale sunt deschise local pentru a putea demonstra CRUD-ul. Serverul ascultă doar pe `127.0.0.1` și este destinat demonstrării locale, nu publicării pe internet.

