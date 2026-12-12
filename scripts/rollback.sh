#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

ENVIRONMENT="${1:?Használat: scripts/rollback.sh <staging|production>}"
KUBECTL_BIN="${KUBECTL_BIN:-kubectl}"
DEPLOY_TIMEOUT="${DEPLOY_TIMEOUT:-240}"
BRANCH="${BRANCH:-main}"

case "$ENVIRONMENT" in
  staging) NS="lovaspont-staging"; APP="lovaspont-staging" ;;
  production|prod) ENVIRONMENT="production"; NS="lovaspont-prod"; APP="lovaspont-prod" ;;
  *) echo "Ismeretlen környezet: $ENVIRONMENT" >&2; exit 1 ;;
esac

SUBJECT="$(git log -1 --format=%s)"
case "$SUBJECT" in
  deploy\(*|release\(*) ;;
  *)
    echo "A HEAD nem deploy commit, rollback megszakítva: $SUBJECT" >&2
    exit 1
    ;;
esac

echo "=== rollback $ENVIRONMENT ==="
echo "visszavont commit: $(git log -1 --format='%h %s')"
git revert --no-edit HEAD
git push origin "HEAD:${BRANCH}"
echo "új HEAD: $(git log -1 --format='%h %s')"

"$KUBECTL_BIN" -n argocd annotate application "$APP" argocd.argoproj.io/refresh=normal --overwrite >/dev/null || true

deadline=$(( $(date +%s) + DEPLOY_TIMEOUT ))
while [ "$(date +%s)" -lt "$deadline" ]; do
  sync="$("$KUBECTL_BIN" -n argocd get application "$APP" -o jsonpath='{.status.sync.status}' 2>/dev/null || true)"
  health="$("$KUBECTL_BIN" -n argocd get application "$APP" -o jsonpath='{.status.health.status}' 2>/dev/null || true)"
  echo "argo: sync=${sync:-?} health=${health:-?}"
  if [ "$sync" = "Synced" ] && [ "$health" = "Healthy" ] && \
     "$KUBECTL_BIN" -n "$NS" rollout status deployment/api --timeout=120s; then
    PF_PORT="${SMOKE_PORT:-18081}"
    "$KUBECTL_BIN" -n "$NS" port-forward svc/api "${PF_PORT}:80" >/tmp/lovaspont-rollback-port-forward.log 2>&1 &
    PF_PID=$!
    trap 'kill "$PF_PID" 2>/dev/null || true' EXIT
    for _ in $(seq 1 30); do
      if curl -fsS "http://127.0.0.1:${PF_PORT}/health" >/dev/null 2>&1; then break; fi
      sleep 1
    done
    scripts/smoke.sh "http://127.0.0.1:${PF_PORT}"
    kill "$PF_PID" 2>/dev/null || true
    trap - EXIT
    echo "=== rollback sikeres: $(git log -1 --format='%h %s') ==="
    exit 0
  fi
  sleep 10
done

echo "!!! a rollback nem lett egészséges" >&2
exit 1
