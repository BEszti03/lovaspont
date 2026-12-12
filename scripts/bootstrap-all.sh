#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

REPO_URL="${REPO_URL:?Add meg a klaszterből elérhető Git repository URL-t: REPO_URL=...}"
KIND_CLUSTER="${KIND_CLUSTER:-lovaspont}"
export KIND_CLUSTER
export KUBE_CONTEXT="${KUBE_CONTEXT:-kind-${KIND_CLUSTER}}"

echo "=== 1/3 kind + Argo CD ==="
scripts/bootstrap-cluster.sh

echo "=== 2/3 kezdő image build + kind load ==="
TAG="$(sed -n 's/^[[:space:]]*newTag:[[:space:]]*//p' deploy/overlays/staging/kustomization.yaml | head -1)"
if [ -n "$TAG" ]; then
  TAG="$TAG" KIND_CLUSTER="$KIND_CLUSTER" scripts/build-image.sh
else
  echo "nincs newTag a staging overlayben; image build kihagyva"
fi

echo "=== 3/3 Terraform + Argo Applicationök ==="
REPO_URL="$REPO_URL" KUBE_CONTEXT="$KUBE_CONTEXT" scripts/bootstrap-gitops.sh

echo
echo "Kész. Ellenőrzés:"
echo "  kubectl -n argocd get applications lovaspont-staging lovaspont-prod"
echo "  kubectl -n lovaspont-staging get pods"
