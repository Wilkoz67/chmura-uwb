#!/usr/bin/env bash
# Lab 5: przyjęcie zlecenia przy wstrzymanym odbiorze, wznowienie i powtórne dostarczenie
# -> dowody/05-stany.txt, dowody/05-powtorne-dostarczenie.txt
source "$(dirname "$0")/wspolne.sh"
API=$(wynik_stosu "$STOS_APP" AdresApi); KOLEJKA=$(wynik_stosu "$STOS_APP" Kolejka)
POWIAZANIE=$(wynik_stosu "$STOS_APP" Powiazanie); START=$(($(date +%s) * 1000))
ID=$(python -c "import uuid; print(uuid.uuid4())" | tr -d '\r')
proba() {  # proba <opis> <metoda> <adres> [treść]
  echo "## $1"; echo "$(date +%H:%M:%S) $2 $3"; [ $# -gt 3 ] && echo "$4"
  curl -sS -X "$2" "$3" ${4:+-H "Content-Type: application/json" --data "$4"} -w '\n-> HTTP %{http_code}\n\n'
}
wymagaj() {  # przepuszcza tekst dalej i przerywa skrypt, gdy brakuje w nim oczekiwanej wartości
  local tekst; tekst=$(cat); echo "$tekst"; echo
  grep -qF "$1" <<<"$tekst" || { echo "BŁĄD: oczekiwano $1"; exit 1; }
}
zlecenie() { printf '{"requestId":"%s","scenario":"normal","payload":{"sku":"SKU-A","quantity":%s}}' "$ID" "$1"; }
stan_powiazania() { aws lambda get-event-source-mapping --uuid "$POWIAZANIE" --query State --output text | tr -d '\r'; }
ustaw_powiazanie() {  # ustaw_powiazanie <--enabled|--no-enabled> <oczekiwany stan>
  aws lambda update-event-source-mapping --uuid "$POWIAZANIE" "$1" --query State --output text >/dev/null
  for _ in $(seq 60); do [ "$(stan_powiazania)" = "$2" ] && break; sleep 2; done
  echo "$(date +%H:%M:%S) powiązanie kolejki z funkcją: $(stan_powiazania)"; echo
}
rekord() {
  aws dynamodb get-item --table-name mj-zamowienia-zlecenia --consistent-read \
    --key "{\"requestId\":{\"S\":\"$ID\"}}" --query Item --output json | tr -d '\r' |
    python -c "import json,sys; print(json.dumps(json.load(sys.stdin), sort_keys=True))" | tr -d '\r'
}
logi() {  # logi <funkcja> <minimalna liczba wpisów>
  local wpisy=""
  for _ in $(seq 15); do
    wpisy=$(aws logs filter-log-events --log-group-name "/aws/lambda/$1" --start-time "$START" \
      --filter-pattern "\"$ID\"" --query 'events[].message' --output text | tr -d '\r' | tr '\t' '\n' | sed '/^$/d')
    [ "$(grep -c requestId <<<"$wpisy")" -ge "$2" ] && break; sleep 2
  done
  echo "$wpisy"
}
# Po przerwaniu skryptu odbiór też ma zostać włączony
trap 'aws lambda update-event-source-mapping --uuid "$POWIAZANIE" --enabled >/dev/null 2>&1 || true' EXIT
{
  echo "## Wstrzymanie odbioru"; ustaw_powiazanie --no-enabled Disabled
  # Stan Disabled pojawia się, zanim AWS naprawdę przestanie odbierać wiadomości
  sleep 60; echo "$(date +%H:%M:%S) po 60 s zapasu na dokończenie odbioru"; echo
  proba "Nowe zlecenie przy wstrzymanym odbiorze (202)" POST "$API/requests" "$(zlecenie 2)"
  sleep 8
  proba "Odczyt po 8 s: nadal czeka (PENDING)" GET "$API/requests/$ID" | wymagaj '"status": "PENDING"'
  echo "## Wznowienie odbioru"; ustaw_powiazanie --enabled Enabled
  for _ in $(seq 40); do curl -sS "$API/requests/$ID" | grep -q COMPLETED && break; sleep 2; done
  proba "Odczyt po wznowieniu (COMPLETED z decyzją)" GET "$API/requests/$ID" | wymagaj '"status": "COMPLETED"'
  echo "## CloudWatch Logs: API"; logi mj-zamowienia-api 3 | grep -v '"odczyt"'; echo
  echo "## CloudWatch Logs: przetwarzanie"; logi mj-zamowienia-przetwarzanie 2
} | ukryj | tee dowody/05-stany.txt
{
  PRZED=$(rekord)
  proba "Powtórny POST zakończonego zlecenia (200 z wynikiem)" POST "$API/requests" "$(zlecenie 2)"
  proba "To samo ID, zmienione dane (409)" POST "$API/requests" "$(zlecenie 3)"
  echo "## Ponowne dostarczenie tej samej wiadomości przez SQS"
  pokaz aws sqs send-message --queue-url "$KOLEJKA" --message-body "{\"requestId\": \"$ID\"}" --query MessageId --output text
  echo "## CloudWatch Logs: przetwarzanie (drugie wykonanie pominięte)"; logi mj-zamowienia-przetwarzanie 3; echo
  PO=$(rekord)
  echo "## Rekord w tabeli przed i po"; echo "przed: $PRZED"; echo "po:    $PO"
  [ "$PRZED" = "$PO" ] && echo "-> bez zmian" || echo "-> RÓŻNICA"
} | ukryj | tee dowody/05-powtorne-dostarczenie.txt
