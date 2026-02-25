#!/bin/bash
set -euo pipefail

echo "=== Adding Prometheus helm repo ==="
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

echo "=== Installing kube-prometheus-stack ==="
helm install monitoring prometheus-community/kube-prometheus-stack \
    --namespace monitoring \
    --create-namespace \
    --set prometheus.service.type=NodePort \
    --set prometheus.service.nodePort=30090 \
    --set grafana.service.type=NodePort \
    --set grafana.service.nodePort=30030 \
    --set grafana.adminPassword=admin \
    --set prometheus.prometheusSpec.serviceMonitorSelectorNilUsesHelmValues=false \
    --wait --timeout=300s

echo "=== Waiting for monitoring pods ==="
kubectl wait --for=condition=Ready pods --all -n monitoring --timeout=180s

echo "=== Monitoring stack installed ==="
kubectl get pods -n monitoring
echo ""
echo "Prometheus: http://localhost:30090"
echo "Grafana:    http://localhost:30030 (admin/admin)"
