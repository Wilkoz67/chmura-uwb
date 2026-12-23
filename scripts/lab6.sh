#!/usr/bin/env bash
# Lab 6: trzy kontrolowane przypadki oraz analiza próbki z S3 przez działające API
# -> dowody/06-przypadki.txt, dowody/06-wyniki.csv, dowody/06-tabela.md
source "$(dirname "$0")/wspolne.sh"
API=$(wynik_stosu "$STOS_APP" AdresApi); BUCKET=$(wynik_stosu "$STOS_S3" Bucket)
START=$(($(date +%s) * 1000)); mkdir -p build dowody
uuid() { python -c "import uuid; print(uuid.uuid4())" | tr -d '\r'; }
wyslij() {  # wyslij <opis> <id> <scenariusz> <sku> <ilość>
  local tresc; tresc=$(printf '{"requestId":"%s","scenario":"%s","payload":{"sku":"%s","quantity":%s}}' "$2" "$3" "$4" "$5")
  echo "## $1"; echo "$(date +%H:%M:%S) POST $API/requests"; echo "$tresc"
  curl -sS -X POST "$API/requests" -H "Content-Type: application/json" --data "$tresc" -w '\n-> HTTP %{http_code}\n\n'
}
wynik() {  # wynik <opis> <id> <oczekiwany fragment>
  local odp
  for _ in $(seq 60); do odp=$(curl -sS "$API/requests/$2"); grep -q COMPLETED <<<"$odp" && break; sleep 3; done
  echo "## $1"; echo "$(date +%H:%M:%S) GET $API/requests/$2"; echo "$odp"; echo
  grep -qF "$3" <<<"$odp" || { echo "BŁĄD: oczekiwano $3"; exit 1; }
}
Z=$(uuid); O=$(uuid); P=$(uuid)

pokaz aws s3 cp "s3://$BUCKET/student-mj/input/zlecenia.csv" build/probka.csv --no-progress
# Analiza czeka na ponowienia około minuty, więc biegnie równolegle z przypadkami
python analiza/analiza.py build/probka.csv "$API" dowody/06-wyniki.csv > dowody/06-tabela.md & ANALIZA=$!
{
  wyslij "Zatwierdzenie: granica limitu" "$Z" normal SKU-A 5
  wyslij "Odrzucenie: ilość ponad dostępność" "$O" normal SKU-B 3
  wyslij "Awaria przejściowa pierwszej próby" "$P" transient_once SKU-A 1
  wynik "Wynik zatwierdzenia" "$Z" '"APPROVED"'
  wynik "Wynik odrzucenia" "$O" '"REJECTED"'
  wynik "Wynik po awarii przejściowej" "$P" '"APPROVED"'
  echo "## CloudWatch Logs: kolejne próby dla $P (czas UTC)"
  for _ in $(seq 20); do
    LOGI=$(aws logs filter-log-events --log-group-name /aws/lambda/mj-zamowienia-przetwarzanie --start-time "$START" \
      --filter-pattern "\"$P\"" --query 'events[].[timestamp,message]' --output json |
      python -c "import json,sys,datetime as d
for t,m in json.load(sys.stdin): print(d.datetime.fromtimestamp(t/1000,d.timezone.utc).strftime('%H:%M:%S'),m.strip())" | tr -d '\r')
    grep -q '"decyzja"' <<<"$LOGI" && break; sleep 2
  done
  echo "$LOGI"
} | ukryj | tee dowody/06-przypadki.txt
wait "$ANALIZA"; echo; cat dowody/06-tabela.md
