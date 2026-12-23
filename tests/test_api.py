import base64
import json
import uuid

import boto3
import pytest
from botocore.exceptions import EndpointConnectionError
from moto import mock_aws

from zlecenia import api, kolejka, magazyn, przetwarzanie
from zlecenia.wersja import API_VERSION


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
        kolejka._sqs.cache_clear()
        adres = boto3.client("sqs").create_queue(QueueName="test")["QueueUrl"]
        monkeypatch.setenv("KOLEJKA", adres)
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


def test_nowe_zlecenie_czeka_na_wynik(tabela):
    dane = zlecenie()
    kod, odp = post(dane)
    assert kod == 202
    assert odp == {
        "requestId": dane["requestId"],
        "statusUrl": f"https://api.test/requests/{dane['requestId']}",
    }
    assert get(dane["requestId"]) == (
        200,
        {"requestId": dane["requestId"], "status": "PENDING", "apiVersion": API_VERSION},
    )


def test_powtorzenie_przed_wynikiem_zachowuje_jeden_rekord(tabela):
    dane = zlecenie()
    post(dane)
    inna_kolejnosc = dict(reversed(dane.items()), payload={"quantity": 2, "sku": "SKU-A"})
    assert post(inna_kolejnosc)[0] == 202
    assert post({**dane, "requestId": dane["requestId"].upper()})[0] == 202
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
    assert post(zlecenie(), b64=True)[0] == 202


def test_log_zawiera_id_i_wynik(tabela, capsys):
    dane = zlecenie()
    post(dane)
    wpis = json.loads(capsys.readouterr().out)
    assert wpis == {"requestId": dane["requestId"], "etap": "przyjęcie", "wynik": "wysłano do kolejki"}


def wiadomosci():
    """Pobiera wiadomości z kolejki w postaci zdarzenia dla Lambdy."""
    url = kolejka.os.environ["KOLEJKA"]
    odp = boto3.client("sqs").receive_message(QueueUrl=url, MaxNumberOfMessages=10)
    return {
        "Records": [
            {"messageId": w["MessageId"], "body": w["Body"]} for w in odp.get("Messages", [])
        ]
    }


def test_pelny_przebieg_i_ponowny_post(tabela):
    dane = zlecenie()
    post(dane)
    assert przetwarzanie.handler(wiadomosci(), None) == {"batchItemFailures": []}
    kod, odp = get(dane["requestId"])
    assert (kod, odp["status"]) == (200, "COMPLETED")
    assert odp["result"] == {"decision": "APPROVED", "reason": "IN_STOCK"}

    kod, ponowny = post(dane)
    assert kod == 200 and ponowny["result"] == odp["result"]
    assert wiadomosci() == {"Records": []}  # zakończone zlecenie nie wraca do kolejki
    assert post({**dane, "scenario": "transient_once"})[0] == 409


def test_powtorne_dostarczenie_zachowuje_wynik(tabela, monkeypatch, capsys):
    dane = zlecenie()
    post(dane)
    zdarzenie = wiadomosci()
    przetwarzanie.handler(zdarzenie, None)
    przed = tabela.scan()["Items"]
    # Gdyby drugie wykonanie liczyło decyzję ponownie, zapisałoby inny wynik
    monkeypatch.setattr(przetwarzanie, "zdecyduj", lambda p: {"decision": "INNA", "reason": "X"})
    assert przetwarzanie.handler(zdarzenie, None) == {"batchItemFailures": []}
    assert tabela.scan()["Items"] == przed
    assert "pominięto" in capsys.readouterr().out


def test_rownolegle_wykonanie_nie_nadpisuje_wyniku(tabela):
    dane = zlecenie()
    post(dane)
    assert magazyn.zakoncz(dane["requestId"], {"decision": "APPROVED", "reason": "A"})
    assert not magazyn.zakoncz(dane["requestId"], {"decision": "REJECTED", "reason": "B"})
    assert get(dane["requestId"])[1]["result"]["reason"] == "A"


def test_brak_potwierdzenia_sqs_daje_503_i_mozna_ponowic(tabela, monkeypatch):
    dane = zlecenie()

    def awaria(request_id):
        raise EndpointConnectionError(endpoint_url="https://sqs.test")

    with monkeypatch.context() as m:
        m.setattr(kolejka, "wyslij", awaria)
        assert post(dane)[0] == 503
    assert get(dane["requestId"])[1]["status"] == "PENDING"
    assert post(dane)[0] == 202
    assert len(wiadomosci()["Records"]) == 1


def test_szkic_z_lab4_mozna_wyslac_do_kolejki(tabela):
    dane = zlecenie()
    magazyn.utworz(dane, "DRAFT")
    assert post(dane)[0] == 202
    assert get(dane["requestId"])[1]["status"] == "PENDING"


def test_blad_jednego_rekordu_nie_cofa_pozostalych(tabela):
    dane = zlecenie()
    post(dane)
    dobry = wiadomosci()["Records"][0]
    zdarzenie = {
        "Records": [
            {"messageId": "zly-json", "body": "{"},
            {"messageId": "brak", "body": json.dumps({"requestId": str(uuid.uuid4())})},
            dobry,
        ]
    }
    assert przetwarzanie.handler(zdarzenie, None) == {
        "batchItemFailures": [{"itemIdentifier": "zly-json"}, {"itemIdentifier": "brak"}]
    }
    assert get(dane["requestId"])[1]["status"] == "COMPLETED"


def test_awaria_przejsciowa_tylko_przy_pierwszej_probie(tabela, capsys):
    dane = zlecenie(scenario="transient_once")
    assert post(dane)[0] == 202
    zdarzenie = wiadomosci()
    messageId = zdarzenie["Records"][0]["messageId"]
    assert przetwarzanie.handler(zdarzenie, None) == {
        "batchItemFailures": [{"itemIdentifier": messageId}]
    }
    assert get(dane["requestId"])[1] == {
        "requestId": dane["requestId"], "status": "PENDING", "apiVersion": API_VERSION
    }
    assert przetwarzanie.handler(zdarzenie, None) == {"batchItemFailures": []}
    assert get(dane["requestId"])[1]["result"] == {"decision": "APPROVED", "reason": "IN_STOCK"}
    assert "AwariaPrzejsciowa" in capsys.readouterr().out
