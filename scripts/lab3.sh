#!/usr/bin/env bash
# Lab 3: bucket i rola, wgranie próbki, odczyt dozwolony i odmówiony -> dowody/03-odczyty.txt
source "$(dirname "$0")/wspolne.sh"
aws cloudformation deploy --stack-name "$STOS_S3" --template-file infra/lab3-s3.yaml \
  --capabilities CAPABILITY_NAMED_IAM --no-fail-on-empty-changeset
BUCKET=$(wynik_stosu "$STOS_S3" Bucket)
PREFIKS=$(wynik_stosu "$STOS_S3" Prefiks)
WLASNY="s3://$BUCKET/$PREFIKS/input/zlecenia.csv"; KONTROLNY="s3://$BUCKET/kontrola/plik-kontrolny.csv"
mkdir -p build
{
  echo "### Tożsamość wdrażająca: wgranie plików i sprawdzenie, że oba istnieją"
  pokaz aws sts get-caller-identity --query Arn --output text
  pokaz aws s3 cp dane/zlecenia.csv "$WLASNY" --no-progress
  pokaz aws s3 cp dane/plik-kontrolny.csv "$KONTROLNY" --no-progress
  pokaz aws s3 ls "s3://$BUCKET" --recursive
  pokaz aws s3api get-public-access-block --bucket "$BUCKET"

  echo "### Rola mj-zamowienia-odczyt (funkcja mj-zamowienia-proba-odczytu): oba odczyty tą samą rolą"
  for KLUCZ in "$PREFIKS/input/zlecenia.csv" kontrola/plik-kontrolny.csv; do
    aws lambda invoke --function-name mj-zamowienia-proba-odczytu --cli-binary-format raw-in-base64-out \
      --payload "{\"bucket\":\"$BUCKET\",\"klucz\":\"$KLUCZ\"}" build/odczyt.json >/dev/null
    python -c "import json; print(json.dumps(json.load(open('build/odczyt.json', encoding='utf-8')), ensure_ascii=False, indent=2))" | tr -d '\r' | ukryj
    echo
  done
} | tee dowody/03-odczyty.txt
