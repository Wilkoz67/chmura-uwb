import io
import json
import urllib.error

import pytest

from analiza import analiza
from analiza.analiza import podsumuj, tabela
from zlecenia.reguly import zdecyduj


@pytest.mark.parametrize(
    "sku, ilosc, decyzja, powod",
    [
        ("SKU-A", 1, "APPROVED", "IN_STOCK"),
        ("SKU-A", 5, "APPROVED", "IN_STOCK"),  # granica włącznie
        ("SKU-A", 6, "REJECTED", "OUT_OF_STOCK"),
        ("SKU-B", 2, "APPROVED", "IN_STOCK"),
        ("SKU-B", 3, "REJECTED", "OUT_OF_STOCK"),
        ("SKU-X", 1, "REJECTED", "UNKNOWN_SKU"),
        ("sku-a", 1, "REJECTED", "UNKNOWN_SKU"),  # kod produktu rozróżnia wielkość liter
    ],
)
def test_reguly(sku, ilosc, decyzja, powod):
    assert zdecyduj({"sku": sku, "quantity": ilosc}) == {"decision": decyzja, "reason": powod}


def test_kolejne_zlecenia_nie_zmniejszaja_dostepnosci():
    wyniki = [zdecyduj({"sku": "SKU-A", "quantity": 5})["decision"] for _ in range(3)]
    assert wyniki == ["APPROVED"] * 3


def test_podsumowanie_liczy_zlecenia_raz_i_pomija_niezakonczone():
    def w(rid, status, decyzja):
        return {"requestId": rid, "group": "g", "status": status, "decision": decyzja}

    wiersze = [
        w("1", "COMPLETED", "REJECTED"),
        w("1", "COMPLETED", "REJECTED"),
        w("2", "COMPLETED", "APPROVED"),
        w("3", "PENDING", ""),
    ]
    assert podsumuj(wiersze) == {"g": {"zakonczone": 2, "odrzucone": 1, "brak": 1}}
    assert "| `g` | 2 | 1 | 50% |" in tabela(podsumuj(wiersze))


@pytest.mark.parametrize("kod, wywolan", [(503, 2), (409, 1)])
def test_klient_ponawia_tylko_503_z_tym_samym_id(monkeypatch, kod, wywolan):
    wyslane = []

    class Odpowiedz(io.BytesIO):
        status = 202

    def urlopen(zadanie, timeout):
        wyslane.append(json.loads(zadanie.data)["requestId"])
        if len(wyslane) == 1:
            raise urllib.error.HTTPError(zadanie.full_url, kod, "", {}, None)
        return Odpowiedz(b"{}")

    monkeypatch.setattr(analiza.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(analiza.time, "sleep", lambda s: None)
    if kod == 503:
        assert analiza._http("https://api.test", {"requestId": "x"}) == (202, {})
    else:
        with pytest.raises(urllib.error.HTTPError):
            analiza._http("https://api.test", {"requestId": "x"})
    assert wyslane == ["x"] * wywolan
