#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

GITLEAKS="${GITLEAKS:-gitleaks}"
TRIVY="${TRIVY:-trivy}"
SYFT="${SYFT:-syft}"
IMAGE="${IMAGE:-lovaspont/api}"
TAG="${TAG:-$(git rev-parse --short=12 HEAD 2>/dev/null || echo dev)}"
mkdir -p evidence

echo "== tool versions =="
"$GITLEAKS" version
"$TRIVY" --version | head -1
"$SYFT" version | head -1
echo

echo "== gitleaks (teljes Git-történet) =="
"$GITLEAKS" detect --source . --no-banner --redact --exit-code 1 \
  --config .gitleaks.toml --report-format json --report-path evidence/gitleaks.json
echo "gitleaks: OK"
echo

echo "== trivy fs (vulnerability, misconfig, secret) =="
"$TRIVY" fs --scanners vuln,misconfig,secret --severity CRITICAL \
  --exit-code 1 --ignore-unfixed --quiet \
  --skip-dirs .git --skip-dirs .venv --skip-dirs backups --skip-dirs evidence \
  --format json --output evidence/trivy-fs.json .
echo "trivy fs: OK"
echo

echo "== syft SBOM =="
"$SYFT" dir:. --exclude './.git' --exclude './.venv' --exclude './backups' \
  -o spdx-json=evidence/sbom.spdx.json
echo "SBOM: evidence/sbom.spdx.json"
echo

echo "== image build + trivy image =="
if ! docker image inspect "${IMAGE}:${TAG}" >/dev/null 2>&1; then
  TAG="$TAG" IMAGE="$IMAGE" scripts/build-image.sh
fi
"$TRIVY" image --severity CRITICAL --exit-code 1 --ignore-unfixed --quiet \
  --format json --output evidence/trivy-image.json "${IMAGE}:${TAG}"
# A base image környezeti változói között lehet a nyilvános GPG_KEY, amit a
# secret scanner nagy entrópiájú kulcsként jelezhet. A bizonyítékhoz csak a
# sebezhetőségi eredmény kell, a konténer metaadat nem.
jq 'del(.Metadata)' evidence/trivy-image.json > evidence/trivy-image.json.tmp
mv evidence/trivy-image.json.tmp evidence/trivy-image.json
echo "trivy image: OK (${IMAGE}:${TAG})"
echo

echo "security scan finished: $(date -Is)"
