#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

TAG="${TAG:-$(git rev-parse --short=12 HEAD 2>/dev/null || echo dev)}"
IMAGE="${IMAGE:-lovaspont/api}"
KIND_CLUSTER="${KIND_CLUSTER:-}"
KIND_BIN="${KIND_BIN:-kind}"

docker build \
  --label "org.opencontainers.image.revision=$(git rev-parse HEAD 2>/dev/null || echo unknown)" \
  --label "org.opencontainers.image.version=${TAG}" \
  -t "${IMAGE}:${TAG}" \
  .

IMAGE_ID="$(docker image inspect --format '{{.Id}}' "${IMAGE}:${TAG}")"
echo "image: ${IMAGE}:${TAG}"
echo "image id: ${IMAGE_ID}"

if [ -n "$KIND_CLUSTER" ]; then
  "$KIND_BIN" load docker-image "${IMAGE}:${TAG}" --name "$KIND_CLUSTER"
  echo "loaded into kind cluster: ${KIND_CLUSTER}"
fi

echo "built at: $(date -Is)"
