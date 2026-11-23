# Ghid de prezentare

## 1. Tema

„Am ales o publicație online dedicată articolelor sportive. Editorii publică reportaje și analize clasificate pe categorii și etichete. Cititorii pot comenta și reacționa. Prima versiune se concentrează pe conținut editorial, nu pe rezultate live sau calendare de competiții.”

Începe de pe pagina publică **Tribuna**. Arată lista de articole și categoriile Fotbal, Tenis și Baschet; explică pentru cine este site-ul și ce problemă rezolvă.

## 2. Modelarea

Deschide **Panou editorial**, apoi **Modelul datelor**. Prezintă cele opt tabele din `schema.sql` și explică:

- `roles` → `users` este o relație 1:N;
- `categories` → `articles` este o relație 1:N;
- `articles` ↔ `tags` este o relație M:N prin `article_tags`;
- `articles` și `users` se leagă de `comments` și `reactions` prin chei străine;
- cheile unice previn duplicatele pentru email, slug, nume de categorie și reacția aceluiași utilizator.

Arată și numărul de înregistrări de probă, apoi explică faptul că aplicația creează datele la prima pornire.

## 3. CRUD

1. În **Panou editorial**, deschide **Articolele** și apasă **Articol nou**. Completează titlul, categoria, rezumatul și textul, adaugă două etichete și salvează ca ciornă.
2. Arată noul articol în listă. Filtrează după categorie sau caută după titlu.
3. Apasă **Editează**, modifică rezumatul și publică articolul.
4. Deschide articolul, adaugă un comentariu și o reacție. Din detalii poți modifica sau șterge comentariul.
5. Șterge articolul demonstrativ, dacă vrei să arăți și operația Delete.
6. În **Panou editorial**, deschide **Categorii**, creează și modifică o categorie. Încearcă să ștergi una care are articole asociate pentru a arăta protecția cheilor străine.

## Datele inițiale

Sunt incluse rolurile administrator, editor și cititor; patru utilizatori fictivi; categoriile Fotbal, Tenis, Baschet și Sporturi de iarnă; articole publicate și ciorne; comentarii, reacții și etichete.

## Mențiune despre autentificare

Autentificarea și restricțiile reale pe roluri sunt prevăzute pentru etapa următoare. În prezent, funcțiile editoriale sunt deschise în modul local de demonstrare.

