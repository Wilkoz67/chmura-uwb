# Chmura – laboratoria (UWB)

Marek Jancevic

- **Lab 2 – Jedna strona, dwa sposoby udostępnienia** (S3 Website + Lambda Function URL w LocalStack):
  raport [`dowody/02-s3-lambda.md`](dowody/02-s3-lambda.md), polecenia [`dowody/polecenia-lstk.txt`](dowody/polecenia-lstk.txt)
- **Lab 3 – IAM i prywatne S3**: szablon [`infra/lab3-s3.yaml`](infra/lab3-s3.yaml), próbka [`dane/zlecenia.csv`](dane/zlecenia.csv)

## Projekt AWS – ustalenia

| Ustalenie | Wartość |
|---|---|
| Wariant | **Zamówienia** (`sku`, `quantity`) |
| Region | `eu-central-1` (Frankfurt) |
| Oznaczanie zasobów | prefiks `mj-zamowienia-`, stosy CloudFormation `mj-zamowienia-s3` i `mj-zamowienia-app` |
| Dane w S3 | własny prywatny bucket, próbka pod `student-mj/input/`, plik kontrolny pod `kontrola/` |

Doprecyzowanie kontraktu: `requestId` jest zapisywany małymi literami, nieznane pola są odrzucane (400),
a `GET` z tekstem, który nie jest UUID, zwraca 400. `sku` ma do 100 znaków, `quantity` do 1 000 000 000.

### Wdrożenie i próby

```bash
aws login                    # logowanie w przeglądarce (AWS CLI v2)
bash scripts/lab3.sh         # bucket, rola i oba odczyty -> dowody/03-odczyty.txt
```

## Lab 2 – uruchomienie (LocalStack)

```bash
cp .env.example .env        # wpisz LOCALSTACK_AUTH_TOKEN
docker compose up -d
lstk aws s3 ls
```
