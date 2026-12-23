"""Lambda API: POST /requests i GET /requests/{id}."""

import base64
import binascii
import json

from zlecenia import magazyn
from zlecenia.kontrakt import BladDanych, sprawdz_uuid, sprawdz_zlecenie
from zlecenia.wersja import API_VERSION


def _odpowiedz(kod, tresc):
    return {
        "statusCode": kod,
        "headers": {"Content-Type": "application/json; charset=utf-8"},
        "body": json.dumps(tresc, ensure_ascii=False),
    }


def _log(request_id, etap, wynik):
    print(json.dumps({"requestId": request_id, "etap": etap, "wynik": wynik}, ensure_ascii=False))


def _tresc(event):
    tresc = event.get("body") or ""
    if event.get("isBase64Encoded"):
        try:
            return base64.b64decode(tresc).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            raise BladDanych("Treść żądania nie jest poprawnym JSON-em") from None
    return tresc


def _przyjmij(event):
    zlecenie = sprawdz_zlecenie(_tresc(event))
    request_id = zlecenie["requestId"]
    adres = f"https://{event['requestContext']['domainName']}/requests/{request_id}"
    potwierdzenie = {"requestId": request_id, "statusUrl": adres}

    if magazyn.utworz(zlecenie, "DRAFT"):
        _log(request_id, "zapis", "utworzono szkic")
        return _odpowiedz(201, potwierdzenie)

    zapisane = magazyn.odczytaj(request_id)
    if any(zapisane[pole] != zlecenie[pole] for pole in ("scenario", "payload")):
        _log(request_id, "zapis", "konflikt danych")
        return _odpowiedz(409, {"error": "To requestId ma już inne dane"})
    _log(request_id, "zapis", "szkic już istnieje")
    return _odpowiedz(200, potwierdzenie)


def _pokaz(event):
    request_id = sprawdz_uuid(event["pathParameters"]["id"])
    zapisane = magazyn.odczytaj(request_id)
    if zapisane is None:
        _log(request_id, "odczyt", "nie znaleziono")
        return _odpowiedz(404, {"error": "Nie ma zlecenia o tym requestId"})
    _log(request_id, "odczyt", zapisane["status"])
    return _odpowiedz(
        200,
        {"requestId": request_id, "status": zapisane["status"], "apiVersion": API_VERSION},
    )


TRASY = {"POST /requests": _przyjmij, "GET /requests/{id}": _pokaz}


def handler(event, context):
    try:
        return TRASY[event["routeKey"]](event)
    except BladDanych as blad:
        _log(None, event["routeKey"], f"odrzucono: {blad}")
        return _odpowiedz(400, {"error": str(blad)})
