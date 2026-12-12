#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

KIND_CLUSTER="${KIND_CLUSTER:-lovaspont}"
ARGOCD_VERSION="${ARGOCD_VERSION:-v3.5.3}"
KIND_BIN="${KIND_BIN:-kind}"
KUBECTL_BIN="${KUBECTL_BIN:-kubectl}"

echo "=== kind klaszter: $KIND_CLUSTER ==="
if "$KIND_BIN" get clusters | grep -qx "$KIND_CLUSTER"; then
  echo "már létezik"
else
  "$KIND_BIN" create cluster --name "$KIND_CLUSTER" --config infra/kind/kind-config.yaml
fi

"$KUBECTL_BIN" config use-context "kind-${KIND_CLUSTER}"

echo "=== Argo CD ${ARGOCD_VERSION} telepítése ==="
"$KUBECTL_BIN" create namespace argocd --dry-run=client -o yaml | "$KUBECTL_BIN" apply -f -
"$KUBECTL_BIN" apply -n argocd -f \
  "https://raw.githubusercontent.com/argoproj/argo-cd/${ARGOCD_VERSION}/manifests/install.yaml"
"$KUBECTL_BIN" -n argocd rollout status deployment/argocd-server --timeout=300s

echo
echo "Argo CD admin jelszó:"
"$KUBECTL_BIN" -n argocd get secret argocd-initial-admin-secret \
  -o jsonpath='{.data.password}' | base64 -d
echo
echo
echo "Következő lépés (a repository remote-jára push után):"
echo "  REPO_URL='<git url>' KUBE_CONTEXT='kind-${KIND_CLUSTER}' scripts/bootstrap-gitops.sh"
