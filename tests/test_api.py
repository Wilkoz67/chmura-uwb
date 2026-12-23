import base64
import json
import uuid

import boto3
import pytest
from moto import mock_aws

from zlecenia import api, magazyn


@pytest.fixture
def tabela(monkeypatch):
    for nazwa, wartosc in {
        "AWS_ACCESS_KEY_ID": "test",
        "AWS_SECRET_ACCESS_KEY": "test",
        "AWS_DEFAULT_REGION": "eu-central-1",
        "TABELA": "test-zlecenia",
    }.items():
        monkeypatch.setenv(nazwa, wartosc)
    with mock_aws():
        magazyn._tabela.cache_clear()
        yield boto3.resource("dynamodb").create_table(
            TableName="test-zlecenia",
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": "requestId", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "requestId", "KeyType": "HASH"}],
        )
        magazyn._tabela.cache_clear()


def zlecenie(**zmiany):
    return {
        "requestId": str(uuid.uuid4()),
        "scenario": "normal",
        "payload": {"sku": "SKU-A", "quantity": 2},
        **zmiany,
    }


def post(dane, b64=False):
    tresc = dane if isinstance(dane, str) else json.dumps(dane)
    if b64:
        tresc = base64.b64encode(tresc.encode()).decode()
    return wywolaj({"routeKey": "POST /requests", "body": tresc, "isBase64Encoded": b64})


def get(request_id):
    return wywolaj({"routeKey": "GET /requests/{id}", "pathParameters": {"id": request_id}})


def wywolaj(event):
    odp = api.handler({"requestContext": {"domainName": "api.test"}, **event}, None)
    return odp["statusCode"], json.loads(odp["body"])


def test_nowe_zlecenie_tworzy_szkic_do_odczytu(tabela):
    dane = zlecenie()
    kod, odp = post(dane)
    assert kod == 201
    assert odp == {
        "requestId": dane["requestId"],
        "statusUrl": f"https://api.test/requests/{dane['requestId']}",
    }
    assert get(dane["requestId"]) == (
        200,
        {"requestId": dane["requestId"], "status": "DRAFT", "apiVersion": "1.0.0"},
    )


def test_powtorzenie_zachowuje_jeden_szkic(tabela):
    dane = zlecenie()
    post(dane)
    inna_kolejnosc = dict(reversed(dane.items()), payload={"quantity": 2, "sku": "SKU-A"})
    assert post(inna_kolejnosc)[0] == 200
    assert post({**dane, "requestId": dane["requestId"].upper()})[0] == 200
    assert tabela.scan()["Count"] == 1


@pytest.mark.parametrize(
    "zmiana", [{"payload": {"sku": "SKU-A", "quantity": 3}}, {"scenario": "transient_once"}]
)
def test_zmiana_danych_daje_konflikt_i_zachowuje_rekord(tabela, zmiana):
    dane = zlecenie()
    post(dane)
    przed = tabela.scan()["Items"]
    assert post({**dane, **zmiana})[0] == 409
    assert tabela.scan()["Items"] == przed


@pytest.mark.parametrize(
    "dane",
    [
        "{zly json",
        "",
        "[]",
        "null",
        zlecenie(requestId="123"),
        zlecenie(requestId=7),
        zlecenie(scenario="inny"),
        zlecenie(scenario=[]),
        zlecenie(payload=None),
        zlecenie(payload={"sku": "SKU-A"}),
        zlecenie(payload={"sku": "  ", "quantity": 1}),
        zlecenie(payload={"sku": "\ud800", "quantity": 1}),
        zlecenie(payload={"sku": "SKU-A", "quantity": 0}),
        zlecenie(payload={"sku": "SKU-A", "quantity": -1}),
        zlecenie(payload={"sku": "SKU-A", "quantity": 1.5}),
        zlecenie(payload={"sku": "SKU-A", "quantity": "2"}),
        zlecenie(payload={"sku": "SKU-A", "quantity": True}),
        zlecenie(payload={"sku": "SKU-A", "quantity": 10**40}),
        zlecenie(payload={"sku": "SKU-A", "quantity": 1, "cena": 5}),
        zlecenie(dodatkowe=1),
    ],
)
def test_bledne_dane_daja_400_i_nic_nie_zapisuja(tabela, dane):
    kod, odp = post(dane)
    assert kod == 400 and odp["error"]
    assert tabela.scan()["Count"] == 0


def test_nieznane_id_404_a_niepoprawne_400(tabela):
    assert get(str(uuid.uuid4()))[0] == 404
    assert get("abc")[0] == 400


def test_tresc_base64(tabela):
    assert post(zlecenie(), b64=True)[0] == 201


def test_log_zawiera_id_i_wynik(tabela, capsys):
    dane = zlecenie()
    post(dane)
    wpis = json.loads(capsys.readouterr().out)
    assert wpis == {"requestId": dane["requestId"], "etap": "zapis", "wynik": "utworzono szkic"}
