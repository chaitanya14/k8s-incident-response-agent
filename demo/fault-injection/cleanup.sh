#!/bin/bash
set -euo pipefail

echo "=== Resetting all fault injections ==="

echo "Rolling back nginx-web..."
kubectl rollout undo deployment/nginx-web -n demo-apps 2>/dev/null || true

echo "Rolling back leaky-app..."
kubectl rollout undo deployment/leaky-app -n demo-apps 2>/dev/null || true

echo "Rolling back frontend-app..."
kubectl rollout undo deployment/frontend-app -n demo-apps 2>/dev/null || true

echo ""
echo "Waiting for rollouts to complete..."
kubectl rollout status deployment --all -n demo-apps --timeout=120s

echo ""
echo "=== All workloads restored ==="
kubectl get pods -n demo-apps
