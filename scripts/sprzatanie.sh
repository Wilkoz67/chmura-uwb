#!/usr/bin/env bash
# Usuwa WSZYSTKIE zasoby projektu z AWS i lokalny klaster. Uruchamiać dopiero po odbiorze:
#   bash scripts/sprzatanie.sh TAK
source "$(dirname "$0")/wspolne.sh"
[ "${1:-}" = TAK ] || { echo "Usunie API, funkcje, kolejki, tabelę, S3, ECR i role. Aby potwierdzić: bash scripts/sprzatanie.sh TAK"; exit 1; }
POWIAZANIE=$(wynik_stosu "$STOS_APP" Powiazanie || true); BUCKET=$(wynik_stosu "$STOS_S3" Bucket || true)
# Najpierw koniec odbioru z kolejki, potem zasoby
if [ -n "$POWIAZANIE" ]; then
  aws lambda update-event-source-mapping --uuid "$POWIAZANIE" --no-enabled --query State --output text
fi
if [ -n "$BUCKET" ]; then aws s3 rm "s3://$BUCKET" --recursive; fi
for STOS in "$STOS_APP" "$STOS_S3" mj-zamowienia-github; do aws cloudformation delete-stack --stack-name "$STOS"; done
for STOS in "$STOS_APP" "$STOS_S3" mj-zamowienia-github; do
  aws cloudformation wait stack-delete-complete --stack-name "$STOS" && echo "usunięto stos $STOS"
done
"${KIND:-kind}" delete cluster --name mj-zamowienia || true
echo "Pozostałe zasoby projektu (powinno być pusto):"
aws lambda list-functions --query "Functions[?starts_with(FunctionName,'mj-zamowienia')].FunctionName" --output text
aws logs describe-log-groups --log-group-name-prefix /aws/lambda/mj-zamowienia --query 'logGroups[].logGroupName' --output text
aws s3api list-buckets --query "Buckets[?starts_with(Name,'mj-zamowienia')].Name" --output text
