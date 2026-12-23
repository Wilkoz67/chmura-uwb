"""Wysyła próbkę CSV do API, czeka na decyzje i liczy odsetek odrzuceń w grupach.

Użycie: python analiza/analiza.py <plik.csv> <adres API> <plik wynikowy.csv>
"""

import csv
import json
import sys
import time
import urllib.error
import urllib.request
import uuid

LIMIT_CZEKANIA_S = 240
PROBY_HTTP = 5


def podsumuj(wiersze):
    """Każdy requestId liczy się raz; do odsetka wchodzą tylko zlecenia zakończone."""
    grupy = {}
    for w in {w["requestId"]: w for w in wiersze}.values():
        g = grupy.setdefault(w["group"], {"zakonczone": 0, "odrzucone": 0, "brak": 0})
        if w["status"] != "COMPLETED":
            g["brak"] += 1
            continue
        g["zakonczone"] += 1
        g["odrzucone"] += w["decision"] == "REJECTED"
    return grupy


def tabela(grupy):
    linie = ["| Grupa | Zakończone | Odrzucone biznesowo | Odsetek |", "| --- | ---: | ---: | ---: |"]
    for nazwa, g in grupy.items():
        odsetek = f"{100 * g['odrzucone'] / g['zakonczone']:.0f}%" if g["zakonczone"] else "brak danych"
        linie.append(f"| `{nazwa}` | {g['zakonczone']} | {g['odrzucone']} | {odsetek} |")
    return "\n".join(linie)


def _http(adres, dane=None):
    zadanie = urllib.request.Request(
        adres,
        data=None if dane is None else json.dumps(dane).encode(),
        headers={"Content-Type": "application/json"},
    )
    # 503 oznacza "ponów z tym samym ID", więc powtórka nie utworzy drugiego zlecenia
    for proba in range(1, PROBY_HTTP + 1):
        try:
            with urllib.request.urlopen(zadanie, timeout=15) as odp:
                return odp.status, json.load(odp)
        except urllib.error.HTTPError as blad:
            if blad.code != 503 or proba == PROBY_HTTP:
                raise
            print(f"503, ponowienie {proba}: {adres}", file=sys.stderr)
            time.sleep(proba)


def main(plik, api, wynikowy):
    with open(plik, encoding="utf-8-sig", newline="") as f:
        wiersze = list(csv.DictReader(f))
    for w in wiersze:
        w.update(requestId=str(uuid.uuid4()), status="", decision="", reason="")
        payload = {"sku": w["sku"], "quantity": int(w["quantity"])}
        kod, _ = _http(
            f"{api}/requests",
            {"requestId": w["requestId"], "scenario": w["scenario"], "payload": payload},
        )
        if kod != 202:
            sys.exit(f"{w['caseId']}: oczekiwano 202, jest {kod}")

    koniec = time.monotonic() + LIMIT_CZEKANIA_S
    while czekajace := [w for w in wiersze if w["status"] != "COMPLETED"]:
        if time.monotonic() > koniec:
            break
        time.sleep(3)
        for w in czekajace:
            _, stan = _http(f"{api}/requests/{w['requestId']}")
            w["status"] = stan["status"]
            w.update(stan.get("result", {}))

    with open(wynikowy, "w", encoding="utf-8", newline="") as f:
        zapis = csv.DictWriter(f, fieldnames=list(wiersze[0]), lineterminator="\n")
        zapis.writeheader()
        zapis.writerows(wiersze)
    print(tabela(podsumuj(wiersze)))
    if czekajace:
        sys.exit("Bez wyniku: " + ", ".join(w["caseId"] for w in czekajace))


if __name__ == "__main__":
    main(*sys.argv[1:])
