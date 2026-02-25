#!/bin/bash
set -euo pipefail

if [ -z "${OPENAI_API_KEY:-}" ]; then
  echo "ERROR: OPENAI_API_KEY environment variable is not set."
  echo "Export it with: export OPENAI_API_KEY='your-key-here'"
  exit 1
fi

echo "=== Installing kagent CRDs ==="
helm install kagent-crds oci://ghcr.io/kagent-dev/kagent/helm/kagent-crds \
    --namespace kagent \
    --create-namespace

echo "=== Installing kagent ==="
helm install kagent oci://ghcr.io/kagent-dev/kagent/helm/kagent \
    --namespace kagent \
    --set providers.default=openAI \
    --set providers.openAI.apiKey="$OPENAI_API_KEY"

echo "=== Waiting for kagent pods to be ready ==="
kubectl wait --for=condition=Ready pods --all -n kagent --timeout=180s

echo "=== kagent installed successfully ==="
kubectl get pods -n kagent
echo ""
echo "To open the kagent dashboard, run: kagent dashboard"
