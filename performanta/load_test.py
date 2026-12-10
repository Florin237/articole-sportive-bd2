"""Etapa 4: test de încărcare (load test) pentru site.

Simulează mai mulți utilizatori care folosesc site-ul în același timp. Fiecare utilizator virtual
se autentifică o dată, apoi, cât durează testul, face cereri ca un cititor real:
pagina principală, filtru pe categorie, căutare, pagina unui articol, lista de categorii
și, din când în când, adaugă un comentariu (scriere în baza de date).

La final afișează, pentru fiecare tip de cerere: numărul de cereri, erorile, timpul mediu,
percentilele p50 / p95 / p99 (95% dintre cereri au fost mai rapide decât p95) și
numărul total de cereri pe secundă.

Rulare (din folderul proiectului):
    python performanta/load_test.py                      # pornește singur serverul pe baza mare de test
    python performanta/load_test.py --fara-indecsi       # același test, cu serverul pornit fără indecși
    python performanta/load_test.py --utilizatori 50 --durata 30
    python performanta/load_test.py --url http://127.0.0.1:8765   # pe un server deja pornit (baza demo)

Folosește doar biblioteca standard Python.
"""

from __future__ import annotations

import argparse
import json
import random
import sqlite3
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "performanta.sqlite3"

# (acțiune, pondere): cât de des face un utilizator fiecare lucru
ACTIUNI = [("pagina_principala", 35), ("filtru_categorie", 20), ("cautare", 10),
           ("pagina_articol", 25), ("lista_categorii", 5), ("adauga_comentariu", 5)]
CUVINTE_CAUTARE = ["finala", "derby", "transfer", "medalie", "portar", "turneu"]


class Client:
    def __init__(self, base: str) -> None:
        self.base = base.rstrip("/")
        self.cookie = ""

    def cerere(self, metoda: str, cale: str, corp: Optional[dict] = None) -> Tuple[int, bytes]:
        data = json.dumps(corp).encode("utf-8") if corp is not None else None
        req = urllib.request.Request(self.base + cale, data=data, method=metoda)
        if data is not None:
            req.add_header("Content-Type", "application/json")
        if self.cookie:
            req.add_header("Cookie", self.cookie)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                cookie = resp.headers.get("Set-Cookie")
                if cookie:
                    self.cookie = cookie.split(";", 1)[0]
                return resp.status, resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()


def porneste_server(db: Path, port: int, fara_indecsi: bool) -> Tuple[subprocess.Popen, str]:
    cmd = [sys.executable, str(ROOT / "app.py"), "--db", str(db), "--port", str(port), "--no-browser"]
    if fara_indecsi:
        cmd.append("--fara-indecsi")
    proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    assert proc.stdout is not None
    for linie in proc.stdout:  # serverul afișează URL-ul real (poate alege alt port, dacă e ocupat)
        if "ruleaza la" in linie:
            return proc, linie.split("ruleaza la", 1)[1].strip()
        if proc.poll() is not None:
            break
    raise SystemExit("Serverul nu a pornit.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Load test pentru Tribuna")
    parser.add_argument("--url", help="un server deja pornit; altfel scriptul pornește unul pe baza de test")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="baza folosită când scriptul pornește singur serverul")
    parser.add_argument("--fara-indecsi", action="store_true", help="pornește serverul fără indecșii etapei 4")
    parser.add_argument("--port", type=int, default=8790)
    parser.add_argument("--utilizatori", type=int, default=20, help="utilizatori simultani (implicit 20)")
    parser.add_argument("--durata", type=float, default=20, help="durata testului în secunde (implicit 20)")
    parser.add_argument("--raport", help="scrie rezultatele și într-un fișier Markdown")
    args = parser.parse_args()

    proc = None
    if args.url:
        base = args.url
        conturi = [("cititor1@demo.local", "cititor123"), ("cititor2@demo.local", "cititor123")]
    else:
        db = Path(args.db)
        if not db.exists():
            raise SystemExit("Nu găsesc {}. Rulează întâi: python performanta/genereaza_date.py".format(db))
        proc, base = porneste_server(db, args.port, args.fara_indecsi)
        conturi = [("test{}@perf.local".format(i), "parola123") for i in range(1, args.utilizatori + 1)]

    try:
        rezultate, durata_reala = ruleaza(base, conturi, args)
    finally:
        if proc:
            proc.terminate()
            proc.wait(timeout=10)
    raport(rezultate, durata_reala, args)


def ruleaza(base: str, conturi: List[Tuple[str, str]], args: argparse.Namespace) -> Tuple[Dict[str, List[Tuple[float, int]]], float]:
    pregatire = Client(base)
    categorii = [c["category_id"] for c in json.loads(pregatire.cerere("GET", "/api/categories")[1])]
    articole = [a["article_id"] for a in json.loads(pregatire.cerere("GET", "/api/articles?limit=200")[1])]
    if not articole:
        raise SystemExit("Serverul nu are articole publicate.")

    rezultate: Dict[str, List[Tuple[float, int]]] = defaultdict(list)
    blocare = threading.Lock()
    pornire = threading.Barrier(args.utilizatori + 1)
    stop = threading.Event()
    nume, ponderi = zip(*ACTIUNI)

    def utilizator(index: int) -> None:
        rng = random.Random(index)
        client = Client(base)
        email, parola = conturi[index % len(conturi)]
        try:
            status, _ = client.cerere("POST", "/api/auth/login", {"email": email, "password": parola})
        except OSError:
            status = 0
        if status != 200:
            print("Autentificare eșuată pentru {} ({})".format(email, status))
        pornire.wait()
        while not stop.is_set():
            actiune = rng.choices(nume, ponderi)[0]
            if actiune == "pagina_principala":
                cale, metoda, corp = "/api/articles", "GET", None
            elif actiune == "filtru_categorie":
                cale, metoda, corp = "/api/articles?category={}".format(rng.choice(categorii)), "GET", None
            elif actiune == "cautare":
                cale, metoda, corp = "/api/articles?q={}".format(rng.choice(CUVINTE_CAUTARE)), "GET", None
            elif actiune == "pagina_articol":
                cale, metoda, corp = "/api/articles/{}".format(rng.choice(articole)), "GET", None
            elif actiune == "lista_categorii":
                cale, metoda, corp = "/api/categories", "GET", None
            else:
                cale, metoda, corp = "/api/articles/{}/comments".format(rng.choice(articole)), "POST", {"body": "Comentariu din load test."}
            t0 = time.perf_counter()
            try:
                status, _ = client.cerere(metoda, cale, corp)
            except OSError:
                status = 0
            durata = (time.perf_counter() - t0) * 1000
            with blocare:
                rezultate[actiune].append((durata, status))

    fire = [threading.Thread(target=utilizator, args=(i,), daemon=True) for i in range(args.utilizatori)]
    for f in fire:
        f.start()
    print("{} utilizatori autentificați. Testul rulează {:.0f} s...".format(args.utilizatori, args.durata))
    pornire.wait()
    t0 = time.perf_counter()
    time.sleep(args.durata)
    stop.set()
    for f in fire:
        f.join(timeout=60)
    return rezultate, time.perf_counter() - t0


def percentila(valori: List[float], p: float) -> float:
    valori = sorted(valori)
    return valori[min(len(valori) - 1, int(round(p / 100 * (len(valori) - 1))))]


def raport(rezultate: Dict[str, List[Tuple[float, int]]], durata: float, args: argparse.Namespace) -> None:
    mod = "server pe {}".format(args.url) if args.url else ("FĂRĂ indecși" if args.fara_indecsi else "cu indecși")
    linii = ["Load test: {} utilizatori simultani, {:.0f} s, {}".format(args.utilizatori, durata, mod), "",
             "| Cerere | Nr. cereri | Erori | Medie | p50 | p95 | p99 |", "|---|---:|---:|---:|---:|---:|---:|"]
    total, erori_total, toate = 0, 0, []
    for actiune, _ in ACTIUNI:
        date = rezultate.get(actiune, [])
        if not date:
            continue
        timpi = [d for d, _ in date]
        erori = sum(1 for _, s in date if not 200 <= s < 300)
        total += len(date)
        erori_total += erori
        toate += timpi
        linii.append("| {} | {} | {} | {:.1f} ms | {:.1f} ms | {:.1f} ms | {:.1f} ms |".format(
            actiune, len(date), erori, statistics.mean(timpi), percentila(timpi, 50), percentila(timpi, 95), percentila(timpi, 99)))
    if toate:
        linii.append("| **total** | **{}** | **{}** | {:.1f} ms | {:.1f} ms | {:.1f} ms | {:.1f} ms |".format(
            total, erori_total, statistics.mean(toate), percentila(toate, 50), percentila(toate, 95), percentila(toate, 99)))
    linii += ["", "Debit: **{:.1f} cereri/secundă**, erori: {:.2f}%".format(total / durata, 100 * erori_total / max(total, 1))]
    text = "\n".join(linii)
    print("\n" + text)
    if args.raport:
        with open(args.raport, "a", encoding="utf-8") as f:
            f.write(text + "\n\n")
        print("\nRezultatele au fost adăugate în " + args.raport)


if __name__ == "__main__":
    main()
