#!/bin/bash
set -euo pipefail

CLUSTER_NAME="${CLUSTER_NAME:-incident-response-demo}"

echo "=== Creating Kind cluster: ${CLUSTER_NAME} ==="

# Check prerequisites
for cmd in kind kubectl helm; do
  if ! command -v "$cmd" &>/dev/null; then
    echo "ERROR: $cmd is not installed. Please install it first."
    exit 1
  fi
done

# Delete existing cluster if it exists
if kind get clusters 2>/dev/null | grep -q "^${CLUSTER_NAME}$"; then
  echo "Cluster ${CLUSTER_NAME} already exists. Deleting..."
  kind delete cluster --name "$CLUSTER_NAME"
fi

# Create cluster with port mappings
cat <<EOF | kind create cluster --name "$CLUSTER_NAME" --config=-
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
    extraPortMappings:
      - containerPort: 30080
        hostPort: 30080
        protocol: TCP
      - containerPort: 30090
        hostPort: 30090
        protocol: TCP
      - containerPort: 30030
        hostPort: 30030
        protocol: TCP
  - role: worker
  - role: worker
EOF

echo "=== Waiting for nodes to be ready ==="
kubectl wait --for=condition=Ready nodes --all --timeout=120s

echo "=== Kind cluster '${CLUSTER_NAME}' is ready ==="
kubectl cluster-info --context "kind-${CLUSTER_NAME}"
kubectl get nodes
