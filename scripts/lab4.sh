#!/usr/bin/env bash
# Lab 4: próby HTTP na działającym API i odpowiadające im logi -> dowody/04-http.txt
source "$(dirname "$0")/wspolne.sh"
API=$(wynik_stosu "$STOS_APP" AdresApi); START=$(($(date +%s) * 1000))
uuid() { python -c "import uuid; print(uuid.uuid4())" | tr -d '\r'; }
proba() {  # proba <opis> <metoda> <adres> [treść]
  echo "## $1"; echo "$2 $3"; [ $# -gt 3 ] && echo "$4"
  curl -sS -X "$2" "$3" ${4:+-H "Content-Type: application/json" --data "$4"} -w '\n-> HTTP %{http_code}\n\n'
}
zlecenie() { printf '{"requestId":"%s","scenario":"normal","payload":{"sku":"SKU-A","quantity":%s}}' "$1" "$2"; }
ID=$(uuid); ZLY=$(uuid)
{
  proba "Nowe zlecenie (201)" POST "$API/requests" "$(zlecenie "$ID" 2)"
  proba "Odczyt szkicu (200, DRAFT)" GET "$API/requests/$ID"
  proba "Te same dane drugi raz (200)" POST "$API/requests" "$(zlecenie "$ID" 2)"
  proba "To samo ID, inne dane (409)" POST "$API/requests" "$(zlecenie "$ID" 3)"
  echo "## Rekord w tabeli po próbach (ilość nadal 2)"
  pokaz aws dynamodb get-item --table-name mj-zamowienia-zlecenia --consistent-read \
    --key "{\"requestId\":{\"S\":\"$ID\"}}" --query Item --output json
  proba "Błąd składni JSON (400)" POST "$API/requests" '{"requestId":'
  proba "Wartość spoza kontraktu (400)" POST "$API/requests" "$(zlecenie "$ZLY" 0)"
  proba "Odrzucone zlecenie nie zostało zapisane (404)" GET "$API/requests/$ZLY"
  proba "Nieznany UUID (404)" GET "$API/requests/$(uuid)"
  echo "## CloudWatch Logs dla $ID"
  for _ in $(seq 12); do
    LOGI=$(aws logs filter-log-events --log-group-name /aws/lambda/mj-zamowienia-api --start-time "$START" \
      --filter-pattern "\"$ID\"" --query 'events[].message' --output text | tr -d '\r' | tr '\t' '\n' | sed '/^$/d')
    [ "$(grep -c requestId <<<"$LOGI")" -ge 4 ] && break; sleep 3
  done
  echo "$LOGI"
} | tee dowody/04-http.txt
