"""Stan zleceń w DynamoDB."""

import os
from functools import lru_cache

import boto3
from botocore.exceptions import ClientError


@lru_cache(maxsize=1)
def _tabela():
    return boto3.resource("dynamodb").Table(os.environ["TABELA"])


def utworz(zlecenie, status):
    """Zapisuje zlecenie tylko pod wolnym ID. Zwraca False, gdy ID już istnieje."""
    try:
        _tabela().put_item(
            Item={**zlecenie, "status": status},
            ConditionExpression="attribute_not_exists(requestId)",
        )
        return True
    except ClientError as blad:
        if blad.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise


def odczytaj(request_id):
    """Odczyt spójny, żeby GET zaraz po POST widział zapisany stan."""
    return _tabela().get_item(Key={"requestId": request_id}, ConsistentRead=True).get("Item")


def _zmien_warunkowo(request_id, z_statusu, na_status, wynik=None):
    """Zmienia stan tylko z oczekiwanego. Zwraca False, gdy stan jest już inny."""
    ustaw = "SET #s = :nowy"
    wartosci = {":nowy": na_status, ":stary": z_statusu}
    nazwy = {"#s": "status"}
    if wynik is not None:
        ustaw += ", #r = :wynik"
        wartosci[":wynik"] = wynik
        nazwy["#r"] = "result"
    try:
        _tabela().update_item(
            Key={"requestId": request_id},
            UpdateExpression=ustaw,
            ConditionExpression="#s = :stary",
            ExpressionAttributeNames=nazwy,
            ExpressionAttributeValues=wartosci,
        )
        return True
    except ClientError as blad:
        if blad.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise


def szkic_do_kolejki(request_id):
    return _zmien_warunkowo(request_id, "DRAFT", "PENDING")


def zakoncz(request_id, wynik):
    return _zmien_warunkowo(request_id, "PENDING", "COMPLETED", wynik)


def pierwsza_proba(request_id):
    """Zapisuje ślad pierwszej próby. Zwraca True tylko raz dla danego zlecenia.

    Stan jest w tabeli, bo kolejna próba może trafić do innego środowiska Lambdy.
    """
    try:
        _tabela().update_item(
            Key={"requestId": request_id},
            UpdateExpression="SET pierwszaProba = :tak",
            ConditionExpression="attribute_exists(requestId) AND attribute_not_exists(pierwszaProba)",
            ExpressionAttributeValues={":tak": True},
        )
        return True
    except ClientError as blad:
        if blad.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise
