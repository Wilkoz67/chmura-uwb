"""Sprawdzanie formatu zlecenia (wariant: zamówienia). Bez reguł biznesowych."""

import json
import re

UUID_RE = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.IGNORECASE)
SCENARIUSZE = ("normal", "transient_once")
MAKS_ILOSC = 1_000_000_000  # limit techniczny, nie dostępność produktu
MAKS_SKU = 100


class BladDanych(ValueError):
    """Niepoprawne dane wejściowe; komunikat trafia do odpowiedzi 400."""


def sprawdz_uuid(wartosc):
    if not isinstance(wartosc, str) or not UUID_RE.fullmatch(wartosc):
        raise BladDanych("requestId musi być identyfikatorem UUID")
    return wartosc.lower()  # ten sam UUID zapisany inną wielkością liter to to samo ID


def _tylko_pola(obiekt, pola, nazwa):
    if not isinstance(obiekt, dict):
        raise BladDanych(f"{nazwa} musi być obiektem JSON")
    brak = [p for p in pola if p not in obiekt]
    if brak:
        raise BladDanych(f"{nazwa}: brak pól: {', '.join(brak)}")
    if len(obiekt) != len(pola):
        raise BladDanych(f"{nazwa}: dozwolone są tylko pola: {', '.join(pola)}")


def sprawdz_payload(payload):
    """Sprawdza pola zamówienia. Używane przez API i przez kontener."""
    _tylko_pola(payload, ("sku", "quantity"), "payload")
    sku, ilosc = payload["sku"], payload["quantity"]
    if not isinstance(sku, str) or not sku.strip() or len(sku) > MAKS_SKU or not sku.isprintable():
        raise BladDanych(f"sku musi być niepustym tekstem do {MAKS_SKU} znaków")
    # bool jest w Pythonie podtypem int, dlatego type(), a nie isinstance()
    if type(ilosc) is not int or not 0 < ilosc <= MAKS_ILOSC:
        raise BladDanych("quantity musi być dodatnią liczbą całkowitą")
    return {"sku": sku, "quantity": ilosc}


def sprawdz_zlecenie(tresc):
    """Zamienia treść żądania na sprawdzone zlecenie albo zgłasza BladDanych."""
    try:
        dane = json.loads(tresc)
    except (TypeError, ValueError, RecursionError):
        raise BladDanych("Treść żądania nie jest poprawnym JSON-em") from None

    _tylko_pola(dane, ("requestId", "scenario", "payload"), "Zlecenie")
    request_id = sprawdz_uuid(dane["requestId"])
    if dane["scenario"] not in SCENARIUSZE:
        raise BladDanych("scenario musi mieć wartość normal lub transient_once")

    return {
        "requestId": request_id,
        "scenario": dane["scenario"],
        "payload": sprawdz_payload(dane["payload"]),
    }
