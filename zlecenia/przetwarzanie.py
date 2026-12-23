"""Lambda przetwarzająca: SQS -> decyzja -> DynamoDB."""

import json

from zlecenia import magazyn
from zlecenia.logi import log
from zlecenia.reguly import zdecyduj


class AwariaPrzejsciowa(Exception):
    """Kontrolowany błąd pierwszej próby dla scenariusza transient_once."""


def _obsluz(request_id):
    zlecenie = magazyn.odczytaj(request_id)
    if zlecenie is None:
        raise LookupError("brak zlecenia w tabeli")
    if zlecenie["status"] == "COMPLETED":
        log(request_id, "przetwarzanie", "pominięto: wynik już zapisany")
        return
    log(request_id, "przetwarzanie", "start")
    if zlecenie["scenario"] == "transient_once" and magazyn.pierwsza_proba(request_id):
        raise AwariaPrzejsciowa("kontrolowany błąd pierwszej próby")
    wynik = zdecyduj(zlecenie["payload"])
    # Warunek w zapisie chroni też przed dwoma równoległymi wykonaniami
    if magazyn.zakoncz(request_id, wynik):
        log(request_id, "decyzja", f"{wynik['decision']} {wynik['reason']}")
    else:
        log(request_id, "decyzja", "pominięto: wynik zapisało inne wykonanie")


def handler(event, context):
    nieudane = []
    for rekord in event["Records"]:
        request_id = None
        try:
            request_id = json.loads(rekord["body"])["requestId"]
            _obsluz(request_id)
        except Exception as blad:  # błąd jednego rekordu nie cofa pozostałych
            log(request_id, "przetwarzanie", f"błąd, do ponowienia: {type(blad).__name__}: {blad}")
            nieudane.append({"itemIdentifier": rekord["messageId"]})
    return {"batchItemFailures": nieudane}
