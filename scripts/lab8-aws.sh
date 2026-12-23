#!/usr/bin/env bash
# Lab 8, część B: jedno nowe zlecenie przez cały system w AWS -> dowody/08-aws.txt
source "$(dirname "$0")/wspolne.sh"
API=$(wynik_stosu "$STOS_APP" AdresApi); START=$(($(date +%s) * 1000)); mkdir -p dowody
ID=$(python -c "import uuid; print(uuid.uuid4())" | tr -d '\r')
TRESC=$(printf '{"requestId":"%s","scenario":"normal","payload":{"sku":"SKU-B","quantity":2}}' "$ID")
proba() {  # proba <opis> <metoda> <adres> [treść]
  echo "## $1"; echo "$2 $3"; [ $# -gt 3 ] && echo "$4"
  curl -sS -X "$2" "$3" ${4:+-H "Content-Type: application/json" --data "$4"} -w '\n-> HTTP %{http_code}\n\n'
}
logi() {  # logi <funkcja> <wpis, na który czekamy>
  local wpisy=""
  for _ in $(seq 20); do
    wpisy=$(aws logs filter-log-events --log-group-name "/aws/lambda/$1" --start-time "$START" \
      --filter-pattern "\"$ID\"" --query 'events[].message' --output text | tr -d '\r' | tr '\t' '\n' | sed '/^$/d')
    grep -q "$2" <<<"$wpisy" && break; sleep 2
  done
  echo "## CloudWatch Logs: $1"; echo "$wpisy" | grep -v '"odczyt"'; echo
}
{
  proba "Nowe zlecenie (202)" POST "$API/requests" "$TRESC"
  for _ in $(seq 30); do curl -sS "$API/requests/$ID" | grep -q COMPLETED && break; sleep 1; done
  proba "Wynik (COMPLETED)" GET "$API/requests/$ID"
  proba "To samo zlecenie jeszcze raz (200, ten sam wynik)" POST "$API/requests" "$TRESC"
  logi mj-zamowienia-api 'już zakończone'; logi mj-zamowienia-przetwarzanie '"decyzja"'
  if command -v gh >/dev/null; then
    echo "## Ostatnie udane wdrożenie z GitHub Actions"
    gh run list --workflow ci-cd.yml --branch main --event push --status success -L1 --json url,headSha,displayTitle \
      --jq '.[]|"\(.displayTitle)\ncommit \(.headSha[:12])\n\(.url)"'
  fi
} | ukryj | tee dowody/08-aws.txt
