#!/usr/bin/env bash
set -euo pipefail

# Használat: REPO=owner/name scripts/configure-branch-protection.sh
# A repó publikálása után egyszer lefuttatandó. A "CI / CI required" check
# a .github/workflows/ci.yml ci-ok jobja.
REPO="${REPO:?Add meg a repositoryt: REPO=owner/name}"
BRANCH="${BRANCH:-main}"

gh api --method PUT "repos/${REPO}/branches/${BRANCH}/protection" \
  --input docs/branch-protection.json >/dev/null

echo "Branch protection beállítva: ${REPO}@${BRANCH}"
gh api "repos/${REPO}/branches/${BRANCH}/protection" \
  --jq '{required_status_checks: .required_status_checks.contexts, enforce_admins: .enforce_admins.enabled, reviews: .required_pull_request_reviews.required_approving_review_count}'
