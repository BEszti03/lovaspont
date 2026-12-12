#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

REPO_URL="${REPO_URL:?Add meg a klaszterből elérhető Git repository URL-t (REPO_URL=...)}"
KUBE_CONTEXT="${KUBE_CONTEXT:-kind-lovaspont}"
KUBECONFIG_PATH="${KUBECONFIG:-$HOME/.kube/config}"

echo "=== Terraform: névterek + Argo CD Applicationök ==="
terraform -chdir=infra/terraform init -input=false
terraform -chdir=infra/terraform apply -auto-approve -input=false \
  -var "kube_context=${KUBE_CONTEXT}" \
  -var "kubeconfig_path=${KUBECONFIG_PATH}" \
  -var "repo_url=${REPO_URL}"

echo
echo "=== Argo CD szinkronizáció ==="
for app in lovaspont-staging lovaspont-prod; do
  for _ in $(seq 1 60); do
    status="$(kubectl -n argocd get application "$app" -o jsonpath='{.status.sync.status}/{.status.health.status}' 2>/dev/null || true)"
    echo "$app: $status"
    [ "$status" = "Synced/Healthy" ] && break
    sleep 5
  done
done
