#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

ENVIRONMENT="${1:?Használat: scripts/deploy.sh <staging|production> [tag]}"
TAG="${2:-$(git rev-parse --short=12 HEAD)}"
KUBECTL_BIN="${KUBECTL_BIN:-kubectl}"
IMAGE="${IMAGE:-lovaspont/api}"
KIND_CLUSTER="${KIND_CLUSTER:-}"
SKIP_BUILD="${SKIP_BUILD:-0}"
DEPLOY_TIMEOUT="${DEPLOY_TIMEOUT:-240}"
BRANCH="${BRANCH:-main}"

case "$ENVIRONMENT" in
  staging)
    NS="lovaspont-staging"
    APP="lovaspont-staging"
    OVERLAY="deploy/overlays/staging/kustomization.yaml"
    ;;
  production|prod)
    ENVIRONMENT="production"
    NS="lovaspont-prod"
    APP="lovaspont-prod"
    OVERLAY="deploy/overlays/production/kustomization.yaml"
    ;;
  *)
    echo "Ismeretlen környezet: $ENVIRONMENT" >&2
    exit 1
    ;;
esac

echo "=== deploy $ENVIRONMENT / $TAG ==="
echo "namespace: $NS"
echo "app: $APP"

if [ "$SKIP_BUILD" != "1" ]; then
  TAG="$TAG" IMAGE="$IMAGE" KIND_CLUSTER="$KIND_CLUSTER" scripts/build-image.sh
else
  echo "build skipped (SKIP_BUILD=1), tag=$TAG"
fi

python3 scripts/update-image.py "$OVERLAY" --name "$IMAGE" --tag "$TAG"
git add "$OVERLAY"
if git diff --cached --quiet; then
  echo "nincs változás a kívánt állapotban"
  PUSHED=0
else
  git commit -m "deploy($ENVIRONMENT): image ${IMAGE}:${TAG}"
  git push origin "HEAD:${BRANCH}"
  PUSHED=1
fi

REVISION="$(git rev-parse HEAD)"
"$KUBECTL_BIN" -n argocd annotate application "$APP" argocd.argoproj.io/refresh=normal --overwrite >/dev/null || true

wait_healthy() {
  local deadline=$(( $(date +%s) + DEPLOY_TIMEOUT ))
  while [ "$(date +%s)" -lt "$deadline" ]; do
    local sync health revision image
    sync="$("$KUBECTL_BIN" -n argocd get application "$APP" -o jsonpath='{.status.sync.status}' 2>/dev/null || true)"
    health="$("$KUBECTL_BIN" -n argocd get application "$APP" -o jsonpath='{.status.health.status}' 2>/dev/null || true)"
    revision="$("$KUBECTL_BIN" -n argocd get application "$APP" -o jsonpath='{.status.sync.revision}' 2>/dev/null || true)"
    image="$("$KUBECTL_BIN" -n "$NS" get deployment api -o jsonpath='{.spec.template.spec.containers[0].image}' 2>/dev/null || true)"
    echo "argo: sync=${sync:-?} health=${health:-?} revision=${revision:0:12} image=${image:-?}"
    if [ "$sync" = "Synced" ] && [ "$health" = "Healthy" ] && \
       [ "${revision:0:12}" = "${REVISION:0:12}" ] && \
       [[ "$image" == *"$TAG"* ]]; then
      if "$KUBECTL_BIN" -n "$NS" rollout status deployment/api --timeout=120s; then
        return 0
      fi
    fi
    sleep 10
  done
  return 1
}

if ! wait_healthy; then
  echo "!!! a release nem lett egészséges – automatikus visszagörgetés" >&2
  "$KUBECTL_BIN" -n "$NS" get pods -o wide || true
  "$KUBECTL_BIN" -n "$NS" describe deployment api | tail -40 || true
  if [ "$PUSHED" = "1" ]; then
    scripts/rollback.sh "$ENVIRONMENT" || true
  fi
  exit 1
fi

RUNNING_IMAGE="$("$KUBECTL_BIN" -n "$NS" get deployment api -o jsonpath='{.spec.template.spec.containers[0].image}' 2>/dev/null || true)"
echo "running image: ${RUNNING_IMAGE:-?}"
case "$RUNNING_IMAGE" in
  *":${TAG}"|*"@sha256:${TAG#sha256:}") ;;
  *)
    echo "!!! a futó image nem a kívánt verzió (várt: $TAG)" >&2
    if [ "$PUSHED" = "1" ]; then scripts/rollback.sh "$ENVIRONMENT" || true; fi
    exit 1
    ;;
esac

echo "rollout ok; smoke teszt port-forwarddal"
PF_PORT="${SMOKE_PORT:-18080}"
"$KUBECTL_BIN" -n "$NS" port-forward svc/api "${PF_PORT}:80" >/tmp/lovaspont-port-forward.log 2>&1 &
PF_PID=$!
trap 'kill "$PF_PID" 2>/dev/null || true' EXIT
for _ in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:${PF_PORT}/health" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done
scripts/smoke.sh "http://127.0.0.1:${PF_PORT}"
kill "$PF_PID" 2>/dev/null || true
trap - EXIT

echo "=== deploy $ENVIRONMENT sikeres: $TAG ($(date -Is)) ==="
