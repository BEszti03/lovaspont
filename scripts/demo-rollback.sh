#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

# Szándékosan nem létező image tag: a rollouts nem lesz egészséges, a deploy.sh
# észleli és visszagörgeti az előző jó commitra.
BAD_TAG="sha-missing-$(date +%s)"
export SKIP_BUILD=1
export DEPLOY_TIMEOUT="${DEPLOY_TIMEOUT:-90}"

echo "=== szándékosan hibás release: $BAD_TAG ==="
set +e
TAG="$BAD_TAG" scripts/deploy.sh staging "$BAD_TAG"
STATUS=$?
set -e

echo "deploy exit code: $STATUS"
if [ "$STATUS" -eq 0 ]; then
  echo "HIBA: a hibás release nem bukott meg" >&2
  exit 1
fi

echo "=== hibás release észlelve, rollback lefutott ==="
kubectl -n lovaspont-staging get pods -o wide
kubectl -n argocd get application lovaspont-staging
