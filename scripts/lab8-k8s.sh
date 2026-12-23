#!/usr/bin/env bash
# Lab 8, część A: wersja 1 -> wersja 2 -> rollback do wersji 1 w lokalnym klastrze kind
# Użycie: bash scripts/lab8-k8s.sh <tag wersji 1> <tag wersji 2>    -> dowody/08-kubernetes.txt
source "$(dirname "$0")/wspolne.sh"
V1=$1; V2=$2; NAZWA=mj-zamowienia-reguly; KLASTER=mj-zamowienia; PORT=18081
KIND=${KIND:-kind}; mkdir -p build dowody
# Osobny plik konfiguracji: skrypt nie dotyka innych klastrów z ~/.kube/config
export KUBECONFIG="$(cygpath -m "$PWD" 2>/dev/null || pwd)/build/kubeconfig"
"$KIND" get clusters 2>/dev/null | tr -d '\r' | grep -qx "$KLASTER" || "$KIND" create cluster --name "$KLASTER" --wait 120s
"$KIND" export kubeconfig --name "$KLASTER" 2>/dev/null
[ "$(kubectl config current-context | tr -d '\r')" = "kind-$KLASTER" ] || { echo "Zły kontekst Kubernetes"; exit 1; }

for TAG in "$V1" "$V2"; do
  if ! docker image inspect "$NAZWA:$TAG" >/dev/null 2>&1; then
    REJESTR=$(aws ecr describe-repositories --repository-names "$NAZWA" --query 'repositories[0].repositoryUri' --output text | tr -d '\r')
    aws ecr get-login-password | docker login --username AWS --password-stdin "${REJESTR%%/*}" >/dev/null 2>&1
    docker pull -q "$REJESTR:$TAG" >/dev/null
    docker tag "$REJESTR:$TAG" "$NAZWA:$TAG"
    docker logout "${REJESTR%%/*}" >/dev/null
  fi
  "$KIND" load docker-image "$NAZWA:$TAG" --name "$KLASTER" >/dev/null 2>&1
done

krok() { echo; echo "## $1"; }
sprawdz() {  # czeka na wdrożenie i wysyła zawsze to samo żądanie; $1 = oczekiwany commit
  local odp=""
  kubectl rollout status deployment/mj-reguly --timeout=120s | tail -1
  kubectl get deployment mj-reguly -o jsonpath='{.metadata.annotations.deployment\.kubernetes\.io/revision}{" "}{.spec.template.spec.containers[0].image}{" gotowe pody: "}{.status.readyReplicas}{"\n"}' | sed 's/^/rewizja /'
  kubectl port-forward service/mj-reguly "$PORT:80" >/dev/null 2>&1 & local pf=$!
  for _ in $(seq 20); do
    odp=$(curl -sS -m 5 "http://127.0.0.1:$PORT/decyzja" -H 'Content-Type: application/json' -d '{"sku":"SKU-A","quantity":6}' 2>/dev/null) && break; sleep 0.5
  done
  kill "$pf" 2>/dev/null; wait "$pf" 2>/dev/null || true
  echo 'POST /decyzja {"sku":"SKU-A","quantity":6}'; echo "$odp"
  grep -q "\"commit\": \"$1\"" <<<"$odp" && grep -q OUT_OF_STOCK <<<"$odp" || { echo "BŁĄD: oczekiwano obrazu $1"; exit 1; }
}
{
  echo "kontekst: $(kubectl config current-context)"
  krok "Wersja 1 (obraz $V1)"
  sed -E "s/(image: $NAZWA:).*/\1$V1/" k8s/aplikacja.yaml | kubectl apply -f -
  kubectl annotate deployment/mj-reguly kubernetes.io/change-cause="obraz $V1" --overwrite >/dev/null
  sprawdz "$V1"
  krok "Aktualizacja do wersji 2 (obraz $V2)"
  kubectl set image deployment/mj-reguly "reguly=$NAZWA:$V2"
  kubectl annotate deployment/mj-reguly kubernetes.io/change-cause="obraz $V2" --overwrite >/dev/null
  sprawdz "$V2"
  krok "Rollback"
  kubectl rollout history deployment/mj-reguly | sed '/^$/d'
  kubectl rollout undo deployment/mj-reguly
  sprawdz "$V1"
  kubectl rollout history deployment/mj-reguly | sed '/^$/d'
} | tr -d '\r' | ukryj | tee dowody/08-kubernetes.txt
