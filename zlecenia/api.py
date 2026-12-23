"""Lambda API: POST /requests i GET /requests/{id}."""

import base64
import binascii
import json

from botocore.exceptions import BotoCoreError, ClientError

from zlecenia import kolejka, magazyn
from zlecenia.kontrakt import BladDanych, sprawdz_uuid, sprawdz_zlecenie
from zlecenia.logi import log
from zlecenia.wersja import API_VERSION


def _odpowiedz(kod, tresc):
    return {
        "statusCode": kod,
        "headers": {"Content-Type": "application/json; charset=utf-8"},
        "body": json.dumps(tresc, ensure_ascii=False),
    }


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

    if not magazyn.utworz(zlecenie, "PENDING"):
        zapisane = magazyn.odczytaj(request_id)
        if any(zapisane[pole] != zlecenie[pole] for pole in ("scenario", "payload")):
            log(request_id, "przyjęcie", "konflikt danych")
            return _odpowiedz(409, {"error": "To requestId ma już inne dane"})
        if zapisane["status"] == "COMPLETED":
            log(request_id, "przyjęcie", "już zakończone")
            return _odpowiedz(200, {**_stan(zapisane), "statusUrl": adres})
        if zapisane["status"] == "DRAFT":
            magazyn.szkic_do_kolejki(request_id)

    # Rekord PENDING bez potwierdzonej wysyłki naprawia ponowny POST z tym samym ID
    try:
        kolejka.wyslij(request_id)
    except (BotoCoreError, ClientError) as blad:
        log(request_id, "przyjęcie", f"brak potwierdzenia SQS: {type(blad).__name__}")
        return _odpowiedz(503, {"error": "Nie potwierdzono przyjęcia. Ponów z tym samym requestId"})
    log(request_id, "przyjęcie", "wysłano do kolejki")
    return _odpowiedz(202, potwierdzenie)


def _stan(zapisane):
    stan = {
        "requestId": zapisane["requestId"],
        "status": zapisane["status"],
        "apiVersion": API_VERSION,
    }
    if zapisane["status"] == "COMPLETED":
        stan["result"] = zapisane["result"]
    return stan


def _pokaz(event):
    request_id = sprawdz_uuid(event["pathParameters"]["id"])
    zapisane = magazyn.odczytaj(request_id)
    if zapisane is None:
        log(request_id, "odczyt", "nie znaleziono")
        return _odpowiedz(404, {"error": "Nie ma zlecenia o tym requestId"})
    log(request_id, "odczyt", zapisane["status"])
    return _odpowiedz(200, _stan(zapisane))


TRASY = {"POST /requests": _przyjmij, "GET /requests/{id}": _pokaz}


def handler(event, context):
    try:
        return TRASY[event["routeKey"]](event)
    except BladDanych as blad:
        log(None, event["routeKey"], f"odrzucono: {blad}")
        return _odpowiedz(400, {"error": str(blad)})
