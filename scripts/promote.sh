#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

ENVIRONMENT="${1:?Használat: scripts/promote.sh <staging|production> <digest>}"
DIGEST="${2:?Hiányzó digest}"
KUBECTL_BIN="${KUBECTL_BIN:-kubectl}"
DEPLOY_TIMEOUT="${DEPLOY_TIMEOUT:-300}"
EXPECTED="${DIGEST#sha256:}"

case "$ENVIRONMENT" in
  staging) NS="lovaspont-staging"; APP="lovaspont-staging"; OVERLAY="deploy/overlays/staging/kustomization.yaml" ;;
  production|prod) ENVIRONMENT="production"; NS="lovaspont-prod"; APP="lovaspont-prod"; OVERLAY="deploy/overlays/production/kustomization.yaml" ;;
  *) echo "Ismeretlen környezet: $ENVIRONMENT" >&2; exit 1 ;;
esac

if ! grep -q "$EXPECTED" "$OVERLAY"; then
  echo "A kívánt állapot nem tartalmazza a digestet: $DIGEST ($OVERLAY)" >&2
  exit 1
fi

echo "=== promote $ENVIRONMENT digest=$DIGEST ==="
REVISION="$(git rev-parse HEAD)"
"$KUBECTL_BIN" -n argocd annotate application "$APP" argocd.argoproj.io/refresh=normal --overwrite >/dev/null || true

deadline=$(( $(date +%s) + DEPLOY_TIMEOUT ))
while [ "$(date +%s)" -lt "$deadline" ]; do
  sync="$("$KUBECTL_BIN" -n argocd get application "$APP" -o jsonpath='{.status.sync.status}' 2>/dev/null || true)"
  health="$("$KUBECTL_BIN" -n argocd get application "$APP" -o jsonpath='{.status.health.status}' 2>/dev/null || true)"
  revision="$("$KUBECTL_BIN" -n argocd get application "$APP" -o jsonpath='{.status.sync.revision}' 2>/dev/null || true)"
  image="$("$KUBECTL_BIN" -n "$NS" get deployment api -o jsonpath='{.spec.template.spec.containers[0].image}' 2>/dev/null || true)"
  echo "argo: sync=${sync:-?} health=${health:-?} revision=${revision:0:12} image=${image:-?}"
  if [ "$sync" = "Synced" ] && [ "$health" = "Healthy" ] && \
     [ "${revision:0:12}" = "${REVISION:0:12}" ] && \
     [[ "$image" == *"$EXPECTED"* ]] && \
     "$KUBECTL_BIN" -n "$NS" rollout status deployment/api --timeout=120s; then
    PF_PORT="${SMOKE_PORT:-18082}"
    "$KUBECTL_BIN" -n "$NS" port-forward svc/api "${PF_PORT}:80" >/tmp/lovaspont-promote-port-forward.log 2>&1 &
    PF_PID=$!
    trap 'kill "$PF_PID" 2>/dev/null || true' EXIT
    for _ in $(seq 1 30); do
      if curl -fsS "http://127.0.0.1:${PF_PORT}/health" >/dev/null 2>&1; then break; fi
      sleep 1
    done
    scripts/smoke.sh "http://127.0.0.1:${PF_PORT}"
    kill "$PF_PID" 2>/dev/null || true
    trap - EXIT
    echo "=== promote $ENVIRONMENT sikeres ==="
    exit 0
  fi
  sleep 10
done

echo "!!! a promote nem lett egészséges – rollback" >&2
"$KUBECTL_BIN" -n "$NS" get pods -o wide || true
scripts/rollback.sh "$ENVIRONMENT" || true
exit 1
