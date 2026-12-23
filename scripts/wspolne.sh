# Wspólne ustawienia skryptów (region, nazwy, ukrywanie numeru konta w dowodach)
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export AWS_REGION=eu-central-1 AWS_DEFAULT_REGION=eu-central-1 AWS_PAGER="" PYTHONUTF8=1
export MSYS_NO_PATHCONV=1            # Git Bash: nie zamieniaj /aws/... na ścieżkę Windows
# AWS CLI v2 (potrzebna do "aws login") ma pierwszeństwo przed starszą wersją z pip
for katalog in "$HOME/AppData/Local/Programs/Amazon/AWSCLIV2" "/c/Program Files/Amazon/AWSCLIV2"; do
  if [ -x "$katalog/aws.exe" ]; then PATH="$katalog:$PATH"; break; fi
done
STOS_S3=mj-zamowienia-s3
STOS_APP=mj-zamowienia-app

wynik_stosu() {  # wynik_stosu <stos> <nazwa wyjścia>
  aws cloudformation describe-stacks --stack-name "$1" \
    --query "Stacks[0].Outputs[?OutputKey=='$2'].OutputValue" --output text | tr -d '\r'
}
ukryj() { sed -E 's/[0-9]{12}/<KONTO>/g'; }
pokaz() { echo "\$ $*"; "$@" 2>&1 | tr -d '\r' | ukryj || true; echo; }
