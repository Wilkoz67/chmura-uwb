import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from zlecenia.reguly import zdecyduj
from zlecenia.serwer import Obsluga
from zlecenia.wersja import API_VERSION


@pytest.fixture(scope="module")
def adres():
    serwer = ThreadingHTTPServer(("127.0.0.1", 0), Obsluga)
    threading.Thread(target=serwer.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{serwer.server_port}"
    serwer.shutdown()
    serwer.server_close()


def zapytaj(adres, tresc=None):
    try:
        with urllib.request.urlopen(adres, data=tresc, timeout=5) as odp:
            return odp.status, json.load(odp)
    except urllib.error.HTTPError as blad:
        return blad.code, json.load(blad)


@pytest.mark.parametrize("sku, ilosc", [("SKU-A", 5), ("SKU-A", 6), ("SKU-B", 2), ("SKU-X", 1)])
def test_kontener_zwraca_decyzje_modulu(adres, sku, ilosc):
    payload = {"sku": sku, "quantity": ilosc}
    kod, odp = zapytaj(f"{adres}/decyzja", json.dumps(payload).encode())
    assert kod == 200
    assert odp == {**zdecyduj(payload), "version": API_VERSION, "commit": "lokalny"}


@pytest.mark.parametrize("tresc", [b"{", b"[]", b'{"sku":"SKU-A"}', b'{"sku":"SKU-A","quantity":0}'])
def test_bledne_dane(adres, tresc):
    kod, odp = zapytaj(f"{adres}/decyzja", tresc)
    assert kod == 400 and odp["error"]


def test_trasy(adres):
    assert zapytaj(f"{adres}/zdrowie")[1]["status"] == "ok"
    assert zapytaj(f"{adres}/inna")[0] == 404
    assert zapytaj(f"{adres}/inna", b"{}")[0] == 404
