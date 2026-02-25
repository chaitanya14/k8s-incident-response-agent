#!/bin/bash
set -euo pipefail

echo "============================================"
echo "  SCENARIO 3: Failed Rollout Injection"
echo "============================================"
echo ""
echo "Injecting fault: Pushing bad readiness probe config to frontend-app..."
echo ""

kubectl patch deployment frontend-app -n demo-apps --type='json' -p='[
  {"op": "replace", "path": "/spec/template/spec/containers/0/readinessProbe",
   "value": {"httpGet": {"path": "/nonexistent-health", "port": 9999}, "initialDelaySeconds": 1, "periodSeconds": 2, "failureThreshold": 3}},
  {"op": "replace", "path": "/spec/template/spec/containers/0/image",
   "value": "nginx:1.26"}
]'

echo "Fault injected. New pods will fail readiness checks (wrong port + wrong path)."
echo "The rollout will stall with old pods still serving traffic."
echo ""

# Wait briefly for rollout to start
sleep 3

echo "Rollout status:"
kubectl rollout status deployment/frontend-app -n demo-apps --timeout=10s 2>&1 || true
echo ""
echo "Current pod status:"
kubectl get pods -n demo-apps -l app=frontend-app
echo ""
echo "Now go to the kagent dashboard and ask the incident response agent:"
echo '  "The frontend-app deployment in demo-apps seems stuck after a recent update. Can you investigate?"'
