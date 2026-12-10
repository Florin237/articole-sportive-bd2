# Rezultate: load test

Generat de `python performanta/load_test.py --raport performanta/rezultate-load-test.md` pe baza de test (20.000 articole, 200.000 comentarii). Clientul și serverul rulează pe același calculator (4 nuclee).

Load test: 20 utilizatori simultani, 20 s, cu indecși

| Cerere | Nr. cereri | Erori | Medie | p50 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|
| pagina_principala | 4361 | 0 | 32.6 ms | 32.1 ms | 39.8 ms | 43.6 ms |
| filtru_categorie | 2643 | 0 | 32.2 ms | 31.9 ms | 39.8 ms | 42.9 ms |
| cautare | 1182 | 0 | 32.3 ms | 32.1 ms | 39.8 ms | 43.2 ms |
| pagina_articol | 3014 | 0 | 31.3 ms | 31.1 ms | 38.9 ms | 42.3 ms |
| lista_categorii | 645 | 0 | 32.3 ms | 32.2 ms | 39.5 ms | 46.4 ms |
| adauga_comentariu | 615 | 0 | 31.6 ms | 31.5 ms | 39.0 ms | 45.1 ms |
| **total** | **12460** | **0** | 32.1 ms | 31.8 ms | 39.6 ms | 43.4 ms |

Debit: **622.4 cereri/secundă**, erori: 0.00%

Load test: 20 utilizatori simultani, 49 s, FĂRĂ indecși

| Cerere | Nr. cereri | Erori | Medie | p50 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|
| pagina_principala | 13 | 9 | 26427.4 ms | 30028.0 ms | 30033.5 ms | 31062.0 ms |
| filtru_categorie | 6 | 2 | 18233.5 ms | 12745.8 ms | 31058.3 ms | 31058.3 ms |
| cautare | 2 | 1 | 28691.7 ms | 26322.4 ms | 31061.1 ms | 31061.1 ms |
| pagina_articol | 3 | 1 | 27921.4 ms | 26364.5 ms | 31056.9 ms | 31056.9 ms |
| adauga_comentariu | 3 | 1 | 21029.3 ms | 26324.6 ms | 30009.5 ms | 30009.5 ms |
| **total** | **27** | **14** | 24340.5 ms | 30009.5 ms | 31061.1 ms | 31062.0 ms |

Debit: **0.6 cereri/secundă**, erori: 51.85%

Load test: 50 utilizatori simultani, 20 s, cu indecși

| Cerere | Nr. cereri | Erori | Medie | p50 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|
| pagina_principala | 4086 | 0 | 86.3 ms | 86.3 ms | 101.0 ms | 106.8 ms |
| filtru_categorie | 2356 | 0 | 86.5 ms | 86.8 ms | 100.9 ms | 105.9 ms |
| cautare | 1110 | 0 | 86.3 ms | 86.1 ms | 101.1 ms | 106.6 ms |
| pagina_articol | 2899 | 0 | 85.3 ms | 85.3 ms | 100.0 ms | 105.6 ms |
| lista_categorii | 580 | 0 | 86.1 ms | 86.3 ms | 100.2 ms | 103.9 ms |
| adauga_comentariu | 605 | 0 | 85.6 ms | 85.4 ms | 100.3 ms | 104.3 ms |
| **total** | **11636** | **0** | 86.1 ms | 86.1 ms | 100.7 ms | 106.2 ms |

Debit: **579.7 cereri/secundă**, erori: 0.00%

