#!/usr/bin/env bash
# Tworzy lub aktualizuje zasoby aplikacji i wgrywa kod z katalogu zlecenia/
source "$(dirname "$0")/wspolne.sh"
aws cloudformation deploy --stack-name "$STOS_APP" --template-file infra/aplikacja.yaml \
  --capabilities CAPABILITY_NAMED_IAM --no-fail-on-empty-changeset
python scripts/pakuj.py
for F in mj-zamowienia-api mj-zamowienia-przetwarzanie; do
  aws lambda update-function-code --function-name "$F" \
    --zip-file fileb://build/zlecenia.zip --query LastUpdateStatus --output text
  aws lambda wait function-updated-v2 --function-name "$F"
done
echo "Adres API: $(wynik_stosu "$STOS_APP" AdresApi)"
