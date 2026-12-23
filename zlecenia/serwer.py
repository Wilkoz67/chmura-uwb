"""Prosty interfejs HTTP do modułu reguł, uruchamiany w kontenerze (bez AWS).

POST /decyzja  {"sku": "SKU-A", "quantity": 2}  -> decyzja i wersja
GET  /zdrowie                                   -> gotowość i wersja
"""

import json
import os
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from zlecenia.kontrakt import BladDanych, sprawdz_payload
from zlecenia.reguly import zdecyduj
from zlecenia.wersja import API_VERSION

MAKS_TRESC = 10_000
WERSJA = {"version": API_VERSION, "commit": os.environ.get("COMMIT", "lokalny")}


class Obsluga(BaseHTTPRequestHandler):
    timeout = 10

    def _odpowiedz(self, kod, tresc):
        dane = json.dumps(tresc, ensure_ascii=False).encode()
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(dane)))
        self.end_headers()
        self.wfile.write(dane)

    def do_GET(self):
        if self.path == "/zdrowie":
            return self._odpowiedz(200, {"status": "ok", **WERSJA})
        self._odpowiedz(404, {"error": "Nie ma takiej trasy"})

    def do_POST(self):
        if self.path != "/decyzja":
            return self._odpowiedz(404, {"error": "Nie ma takiej trasy"})
        try:
            dlugosc = int(self.headers.get("Content-Length", ""))
            if not 0 <= dlugosc <= MAKS_TRESC:
                raise ValueError
            payload = json.loads(self.rfile.read(dlugosc))
        except (ValueError, RecursionError):
            return self._odpowiedz(400, {"error": "Treść żądania nie jest poprawnym JSON-em"})
        try:
            self._odpowiedz(200, {**zdecyduj(sprawdz_payload(payload)), **WERSJA})
        except BladDanych as blad:
            self._odpowiedz(400, {"error": str(blad)})


def main():
    # Proces nr 1 w kontenerze domyślnie ignoruje SIGTERM, a Kubernetes zatrzymuje nim pody
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Obsluga).serve_forever()


if __name__ == "__main__":
    main()
