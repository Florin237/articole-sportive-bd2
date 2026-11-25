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

Drepturile sunt verificate pe server, în `app.py`. Interfața doar ascunde butoanele pe care rolul nu le poate folosi.
