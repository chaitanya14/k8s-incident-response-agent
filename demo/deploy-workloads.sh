#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MANIFESTS_DIR="${SCRIPT_DIR}/../k8s-manifests"

echo "=== Creating namespaces ==="
kubectl apply -f "${MANIFESTS_DIR}/namespace.yaml"

echo "=== Deploying sample workloads ==="
kubectl apply -f "${MANIFESTS_DIR}/sample-workloads/"

echo "=== Waiting for workloads to be ready ==="
kubectl wait --for=condition=Available deployment --all -n demo-apps --timeout=120s

echo "=== Sample workloads deployed ==="
kubectl get deployments -n demo-apps
kubectl get pods -n demo-apps
