#!/bin/bash
set -euo pipefail

echo "============================================"
echo "  SCENARIO 1: CrashLoopBackOff Injection"
echo "============================================"
echo ""
echo "Injecting fault: Setting non-existent image tag on nginx-web..."
echo ""

kubectl set image deployment/nginx-web nginx=nginx:DOES-NOT-EXIST-99 -n demo-apps

echo "Fault injected. The nginx-web pods will enter ImagePullBackOff/CrashLoopBackOff."
echo ""
echo "Current pod status:"
kubectl get pods -n demo-apps -l app=nginx-web
echo ""
echo "Now go to the kagent dashboard and ask the incident response agent:"
echo '  "There seem to be issues with the nginx-web deployment in the demo-apps namespace. Can you investigate?"'
echo ""
echo "Watch pods with: kubectl get pods -n demo-apps -l app=nginx-web -w"
