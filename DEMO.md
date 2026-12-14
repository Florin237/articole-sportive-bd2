# Ghid de prezentare

Înainte de verificare, pornește aplicația cu `start-windows.bat` (sau `python app.py`). Dacă vrei să începi cu datele inițiale curate, rulează o dată `python app.py --reset`.

## 0. Tema

„Am ales o publicație online dedicată articolelor sportive. Editorii publică reportaje și analize clasificate pe categorii și etichete. Cititorii pot comenta și reacționa. Prima versiune se concentrează pe conținut editorial, nu pe rezultate live sau calendare de competiții.”

Începe de pe pagina publică **Tribuna**, fără să fii autentificat. Arată lista de articole și categoriile Fotbal, Tenis și Baschet, apoi explică pentru cine este site-ul și ce problemă rezolvă.

## 1. Modelarea

Autentifică-te ca **administrator** (`admin@demo.local` / `admin123`), deschide **Panou editorial**, apoi **Modelul datelor**. Prezintă cele nouă tabele din `schema.sql`:

- `roles` → `users`: relație 1:N (fiecare utilizator are un rol);
- `users` → `sessions`: relație 1:N (un utilizator poate fi autentificat în mai multe browsere);
- `categories` → `articles` și `users` → `articles`: relații 1:N;
- `articles` ↔ `tags`: relație M:N prin tabelul de legătură `article_tags`;
- `comments` și `reactions` leagă articolele de utilizatori prin chei străine;
- cheile unice previn duplicatele pentru email, slug, nume de categorie și reacția aceluiași utilizator.

Arată numărul de rânduri din fiecare tabel și explică faptul că datele de test (fixtures) sunt în `fixtures.py` și se încarcă automat la prima pornire.

## 2. CRUD

1. În **Panou editorial**, deschide **Articole** și apasă **Articol nou**. Completează titlul, categoria, rezumatul și textul, adaugă două etichete și salvează ca ciornă.
2. Arată noul articol în listă. Filtrează după categorie sau caută după titlu.
3. Apasă **Editează**, modifică rezumatul și publică articolul.
4. Deschide articolul, adaugă un comentariu și o reacție. Modifică apoi comentariul.
5. Șterge articolul demonstrativ (operația Delete).
6. În **Categorii**, creează și modifică o categorie. Încearcă să ștergi una care are articole asociate pentru a arăta protecția cheilor străine.

## 3. Autentificare și roluri

1. Apasă **Ieșire**. Ca vizitator neautentificat, deschide un articol: se poate citi, dar comentariul și aprecierea cer autentificare. **Panou editorial** nu apare în meniu.
2. Apasă **Autentificare** → **Creează cont** și creează un cont nou. Contul primește automat rolul **cititor**. Arată că acum poți comenta, dar tot nu vezi panoul editorial.
3. Ieși și intră ca **editor** (`editor@demo.local` / `editor123`). Apare **Panou editorial**. Editorul vede ciornele și le poate edita doar pe ale lui: la articolele scrise de Mara Ionescu (administrator) nu are butoanele **Editează** și **Șterge**. Poate șterge comentariile altora (moderare). Cardul **Utilizatori și roluri** nu apare.
4. Ieși și intră ca **administrator**. Deschide **Utilizatori și roluri**: schimbă rolul unui cont, dezactivează contul `cititor2` și arată că acel cont nu se mai poate autentifica. Încearcă să ștergi un utilizator care are comentarii: baza de date refuză ștergerea, iar soluția este dezactivarea.
5. Arată în **Modelul datelor** că tabelul `sessions` are rânduri noi după autentificări. Explică faptul că parolele sunt salvate doar ca hash PBKDF2 cu sare, iar sesiunea este un cookie HttpOnly al cărui token apare în baza de date doar ca hash SHA-256.

## 4. Performanță

Pregătire, înainte de prezentare (o singură dată): `python performanta/genereaza_date.py` și `python performanta/test_indecsi.py` (durează ~3 minute, deci nu îl rula în fața profesorului; arată raportul generat).

1. Deschide `schema.sql`, secțiunea „Etapa 4”. Explică faptul că SQLite pune index automat doar pe `PRIMARY KEY` și `UNIQUE`, nu și pe cheile străine, și arată 2–3 indecși: cel compus pe `comments(article_id, status, created_at)`, cel pe expresie pentru data publicării și de ce `reactions` avea nevoie de un index nou deși avea deja unul `UNIQUE` (contează prima coloană).
2. Deschide `performanta/rezultate-indecsi.md`. Arată tabelul (pagina principală: ~3,8 s fără indecși, sub 1 ms cu indecși) și compară planul `SCAN cm` cu `SEARCH cm USING COVERING INDEX`.
3. Menționează limita: căutarea `LIKE '%cuvânt%'` nu poate folosi indexul; soluția ar fi `FTS5`.
4. Rulează live load test-ul: `python performanta/load_test.py --durata 10`. Explică ponderile cererilor și coloanele p50 / p95.
5. Rulează `python performanta/load_test.py --durata 10 --fara-indecsi` și arată că, fără indecși, cererile ajung la zeci de secunde și apar erori de timeout (sau arată direct rezultatul din `performanta/rezultate-load-test.md`).
6. Povestește problema găsită de load test: cu mai mulți utilizatori debitul scădea (99 cereri/s la 20 de utilizatori), iar după folosirea unei singure conexiuni, pe rând, a ajuns la ~600 cereri/s.

## 5. Rapoarte

1. Autentificat ca **administrator**, deschide **Panou editorial → Rapoarte**. Arată cele 5 rapoarte și spune că fiecare este o interogare SQL de agregare.
2. Apasă **Previzualizează** la **Statistici pe categorii**. Arată rândul TOTAL și categoria „Sporturi de iarnă”, care apare cu 0 articole publicate datorită `LEFT JOIN`.
3. Descarcă raportul în **PDF** și deschide-l (antet, rânduri alternante, total, număr de pagină).
4. Descarcă **Activitatea autorilor** în **Excel**: arată antetul fix, filtrele de pe coloane și că în rândul TOTAL sunt formule `=SUM(...)`.
5. Descarcă **Clasamentul articolelor** în **CSV** și deschide-l în Excel: diacriticele apar corect, iar coloanele sunt separate.
6. Deschide `rapoarte.py` și arată interogarea de la `categorii`. Explică de ce comentariile și reacțiile se numără întâi pe articol, în subinterogări: un `JOIN` direct cu ambele tabele ar înmulți rândurile și ar umfla sumele.
7. Ieși și intră ca **editor**: raportul „Utilizatori și activitate” nu apare, iar adresa `/api/reports/utilizatori.csv` răspunde cu 403. Ca **cititor**, pagina de rapoarte nu este accesibilă deloc.

## 6. Susținerea finală (aproximativ 10 minute)

Pregătire: pornește aplicația cu `python app.py --reset` și deschide `prezentare/prezentare.html` într-un tab separat (tasta **P** pentru ecran complet). Dacă proiectorul nu merge cu HTML-ul, folosește `prezentare/Tribuna-prezentare.pdf`.

| Timp | Ce prezinți | Slide / aplicație |
|---|---|---|
| 1 min | tema, utilizatorii și etapele realizate | slide-urile 1–3 |
| 1,5 min | modelul de date: 9 tabele, relații, constrângeri | slide 4, apoi **Modelul datelor** în aplicație |
| 2 min | CRUD și roluri: demonstrație live cu cititor, editor, administrator (pașii de la etapele 2 și 3) | slide-urile 5–6, aplicația |
| 1,5 min | performanța: indecși și load test, cu cifrele din tabel | slide 7, `performanta/rezultate-indecsi.md` |
| 2 min | rapoartele: previzualizare și descărcare în cele 3 formate | slide-urile 8–9, aplicația |
| 1 min | arhitectura și concluziile | slide-urile 10–12 |
| restul | întrebări | |

Întrebări posibile și răspunsuri scurte:

- *De ce SQLite?* Nu are nevoie de server separat, deci proiectul pornește oriunde cu Python. Pentru mulți scriitori simultani aș trece pe PostgreSQL; schema s-ar păstra aproape identic.
- *Cum previi SQL injection?* Toate interogările folosesc parametri (`?`), valorile utilizatorului nu sunt lipite în textul SQL.
- *De ce nu salvezi tokenul de sesiune în clar?* Dacă baza ar fi copiată, hash-urile SHA-256 nu pot fi folosite ca să intri în conturi.
- *De ce un index pe `reactions(article_id)` dacă există deja `UNIQUE(user_id, article_id, kind)`?* Un index compus ajută doar când căutarea începe cu prima lui coloană (`user_id`).
- *Cum ai generat Excel și PDF fără biblioteci?* `.xlsx` este o arhivă ZIP cu fișiere XML; PDF-ul este un fișier text cu obiecte (pagini, fonturi, conținut) scris direct din Python.

## Matricea drepturilor

| Acțiune | vizitator | cititor | editor | administrator |
|---|:---:|:---:|:---:|:---:|
| Citește articolele publicate | ✓ | ✓ | ✓ | ✓ |
| Comentează, reacționează, își editează comentariile | | ✓ | ✓ | ✓ |
| Vede ciornele și panoul editorial | | | ✓ | ✓ |
| Creează articole, gestionează categoriile | | | ✓ | ✓ |
| Editează și șterge articole | | | doar ale lui | toate |
| Șterge comentariile altora (moderare) | | | ✓ | ✓ |
| Gestionează utilizatorii și rolurile | | | | ✓ |
| Vede și descarcă rapoartele | | | ✓ (fără raportul de utilizatori) | ✓ |

Drepturile sunt verificate pe server, în `app.py`. Interfața doar ascunde butoanele pe care rolul nu le poate folosi.
