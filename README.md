# Chmura – laboratoria (UWB)

Marek Jancevic

- **Lab 2 – Jedna strona, dwa sposoby udostępnienia** (S3 Website + Lambda Function URL w LocalStack):
  raport [`dowody/02-s3-lambda.md`](dowody/02-s3-lambda.md), polecenia [`dowody/polecenia-lstk.txt`](dowody/polecenia-lstk.txt)
- **Lab 3 – IAM i prywatne S3**: szablon [`infra/lab3-s3.yaml`](infra/lab3-s3.yaml), próbka [`dane/zlecenia.csv`](dane/zlecenia.csv)
- **Lab 4 – HTTP API i DynamoDB**: szablon [`infra/aplikacja.yaml`](infra/aplikacja.yaml), kod [`zlecenia/`](zlecenia), testy [`tests/`](tests)
- **Lab 5 – SQS i przetwarzanie w tle**: [`zlecenia/kolejka.py`](zlecenia/kolejka.py), [`zlecenia/przetwarzanie.py`](zlecenia/przetwarzanie.py),
  dowody [`dowody/05-stany.txt`](dowody/05-stany.txt), [`dowody/05-powtorne-dostarczenie.txt`](dowody/05-powtorne-dostarczenie.txt)
- **Lab 6 – reguły i analiza**: [`zlecenia/reguly.py`](zlecenia/reguly.py), [`analiza/analiza.py`](analiza/analiza.py),
  dowody [`dowody/06-wniosek.md`](dowody/06-wniosek.md), [`dowody/06-przypadki.txt`](dowody/06-przypadki.txt)
- **Lab 7 – Docker i GitHub Actions**: [`Dockerfile`](Dockerfile), [`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml),
  [`infra/github.yaml`](infra/github.yaml), dowody [`dowody/07-wdrozenie.md`](dowody/07-wdrozenie.md)
- **Lab 8 – Kubernetes i odbiór**: [`k8s/aplikacja.yaml`](k8s/aplikacja.yaml), dowody [`dowody/08-kubernetes.txt`](dowody/08-kubernetes.txt)
  (wersja 1 → 2 → 1) i [`dowody/08-aws.txt`](dowody/08-aws.txt) (jedno zlecenie przez cały system)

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
- **Limit równoczesności:** nowe konto AWS uruchamia naraz najwyżej 10 Lambd. Przy pierwszej próbie analizy przetwarzanie zajęło
  wszystkie i API raz odpowiedziało `503`, dlatego kolejka ma teraz `MaximumConcurrency: 5`, a klient analizy ponawia `503` z tym samym ID.
- **`reason`:** `IN_STOCK` (zatwierdzone), `OUT_OF_STOCK` (za duża ilość), `UNKNOWN_SKU` (nieznany produkt).
- **Reguły** (`zlecenia/reguly.py`): SKU-A do 5 sztuk, SKU-B do 2 sztuk włącznie; każde zlecenie liczone od tej samej dostępności.
- **`transient_once`:** pierwsza próba zapisuje w rekordzie znacznik `pierwszaProba` i kończy się błędem. Znacznik jest w DynamoDB,
  bo kolejna próba może trafić do innego środowiska Lambdy. Ponowienie następuje po 60 s (czas ukrycia wiadomości).

### Kontener i automatyczne wdrożenie

- **Kontener** (`zlecenia/serwer.py`) używa tego samego modułu reguł co Lambda, bez dostępu do AWS:
  `POST /decyzja` z `{"sku": "SKU-A", "quantity": 2}` zwraca decyzję, wersję i commit; `GET /zdrowie` służy do sprawdzania gotowości.
- **Pull request** uruchamia testy. **Zmiana na `main`** po udanych testach aktualizuje Lambdę API i publikuje obraz w ECR.
  Zmiany samych dowodów i plików `.md` nie uruchamiają wdrożenia.
- **Dostęp do AWS** przez OIDC, bez stałych kluczy. Rolę `mj-zamowienia-github` może przyjąć tylko to repozytorium z gałęzi `main`.
  Repozytorium ma nowy format tożsamości z numerami ID, dlatego warunek zaufania zawiera `Wilkoz67@…/chmura-uwb@…`.
- **Uprawnienia roli:** kod jednej funkcji `mj-zamowienia-api` i jedno repozytorium ECR. Funkcję przetwarzającą i zasoby
  wdraża `scripts/wdroz.sh`, więc zmianę reguł trzeba wgrać także tym skryptem.

### Wdrożenie i próby

```bash
pip install -r requirements-dev.txt && python -m pytest   # testy lokalne, bez AWS
aws login                    # logowanie w przeglądarce (AWS CLI v2)
bash scripts/lab3.sh         # bucket, rola i oba odczyty -> dowody/03-odczyty.txt
aws cloudformation deploy --stack-name mj-zamowienia-github --template-file infra/github.yaml --capabilities CAPABILITY_NAMED_IAM
bash scripts/wdroz.sh        # tabela, funkcja, API i wgranie kodu
bash scripts/lab4.sh         # próby HTTP z etapu DRAFT (tylko wersja 1.0.0) -> dowody/04-http.txt
bash scripts/lab5.sh         # wstrzymanie i wznowienie kolejki, powtórne dostarczenie -> dowody/05-*.txt
bash scripts/lab6.sh         # trzy przypadki i analiza próbki z S3 -> dowody/06-*
bash scripts/lab8-k8s.sh c6695165b7a7 ace792001f7b   # aktualizacja i rollback w klastrze kind -> dowody/08-kubernetes.txt
bash scripts/lab8-aws.sh     # jedno zlecenie: odpowiedzi API i logi -> dowody/08-aws.txt
bash scripts/sprzatanie.sh TAK   # dopiero po odbiorze: usuwa wszystkie zasoby projektu
```

## Lab 2 – uruchomienie (LocalStack)

```bash
cp .env.example .env        # wpisz LOCALSTACK_AUTH_TOKEN
docker compose up -d
lstk aws s3 ls
```
