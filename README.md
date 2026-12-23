# Chmura – laboratoria (UWB)

Marek Jancevic

- **Lab 2 – Jedna strona, dwa sposoby udostępnienia** (S3 Website + Lambda Function URL w LocalStack):
  raport [`dowody/02-s3-lambda.md`](dowody/02-s3-lambda.md), polecenia [`dowody/polecenia-lstk.txt`](dowody/polecenia-lstk.txt)
- **Lab 3 – IAM i prywatne S3**: szablon [`infra/lab3-s3.yaml`](infra/lab3-s3.yaml), próbka [`dane/zlecenia.csv`](dane/zlecenia.csv)
- **Lab 4 – HTTP API i DynamoDB**: szablon [`infra/aplikacja.yaml`](infra/aplikacja.yaml), kod [`zlecenia/`](zlecenia), testy [`tests/`](tests)
- **Lab 5 – SQS i przetwarzanie w tle**: [`zlecenia/kolejka.py`](zlecenia/kolejka.py), [`zlecenia/przetwarzanie.py`](zlecenia/przetwarzanie.py),
  dowody [`dowody/05-stany.txt`](dowody/05-stany.txt), [`dowody/05-powtorne-dostarczenie.txt`](dowody/05-powtorne-dostarczenie.txt)

## Projekt AWS – ustalenia

| Ustalenie | Wartość |
|---|---|
| Wariant | **Zamówienia** (`sku`, `quantity`) |
| Region | `eu-central-1` (Frankfurt) |
| Oznaczanie zasobów | prefiks `mj-zamowienia-`, stosy CloudFormation `mj-zamowienia-s3` i `mj-zamowienia-app` |
| Dane w S3 | własny prywatny bucket, próbka pod `student-mj/input/`, plik kontrolny pod `kontrola/` |
| `apiVersion` | tekst w postaci `X.Y.Z`, np. `"1.0.0"` (plik `zlecenia/wersja.py`) |

Doprecyzowanie kontraktu: `requestId` jest zapisywany małymi literami, nieznane pola są odrzucane (400),
a `GET` z tekstem, który nie jest UUID, zwraca 400. `sku` ma do 100 znaków, `quantity` do 1 000 000 000.

### Kolejka i przetwarzanie

- **Komunikat SQS** zawiera tylko `{"requestId": "<uuid>"}`. Resztę danych funkcja czyta z DynamoDB, więc jest jedno źródło prawdy.
- **Stany:** `PENDING` → `COMPLETED` (szkic z lab 4: `DRAFT` → `PENDING` → `COMPLETED`). Wynik zapisuje się tylko ze stanu
  `PENDING` (zapis warunkowy), dlatego powtórne lub równoległe wykonanie nie zmieni decyzji.
- **Brak potwierdzenia z SQS** daje `503`, a rekord zostaje w `PENDING`. Ponowny `POST` z tym samym ID wysyła komunikat jeszcze raz.
- **Błąd jednego rekordu w partii** cofa do kolejki tylko ten rekord (`ReportBatchItemFailures`). Po 5 nieudanych próbach
  trafia on do kolejki `mj-zamowienia-bledy`.
- **Czasy:** funkcja ma limit 10 s, wiadomość jest ukryta przez 60 s (6 × limit funkcji, zalecenie AWS).
- **`reason`:** na tym etapie zawsze `DEFAULT_RULE`; pełne reguły w lab 6.

### Wdrożenie i próby

```bash
pip install -r requirements-dev.txt && python -m pytest   # testy lokalne, bez AWS
aws login                    # logowanie w przeglądarce (AWS CLI v2)
bash scripts/lab3.sh         # bucket, rola i oba odczyty -> dowody/03-odczyty.txt
bash scripts/wdroz.sh        # tabela, funkcja, API i wgranie kodu
bash scripts/lab4.sh         # próby HTTP z etapu DRAFT (tylko wersja 1.0.0) -> dowody/04-http.txt
bash scripts/lab5.sh         # wstrzymanie i wznowienie kolejki, powtórne dostarczenie -> dowody/05-*.txt
```

## Lab 2 – uruchomienie (LocalStack)

```bash
cp .env.example .env        # wpisz LOCALSTACK_AUTH_TOKEN
docker compose up -d
lstk aws s3 ls
```
