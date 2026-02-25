#!/bin/bash
set -euo pipefail

echo "============================================"
echo "  SCENARIO 2: OOMKilled Injection"
echo "============================================"
echo ""
echo "Injecting fault: Replacing leaky-app command with memory-consuming script..."
echo ""

kubectl patch deployment leaky-app -n demo-apps --type='json' -p='[
  {"op": "replace", "path": "/spec/template/spec/containers/0/command",
   "value": ["python", "-c", "import time\ndata = []\nwhile True:\n    data.append(bytearray(1024*1024))\n    time.sleep(0.5)"]}
]'

echo "Fault injected. The leaky-app pods will allocate 1MB every 0.5s until OOMKilled (128Mi limit)."
echo ""
echo "Current pod status:"
kubectl get pods -n demo-apps -l app=leaky-app
echo ""
echo "Now go to the kagent dashboard and ask the incident response agent:"
echo '  "The leaky-app pods in demo-apps keep restarting. Can you investigate what is happening?"'
echo ""
echo "Watch pods with: kubectl get pods -n demo-apps -l app=leaky-app -w"
