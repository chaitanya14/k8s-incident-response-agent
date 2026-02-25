.PHONY: setup kind-create install-kagent install-monitoring deploy-workloads \
       build-mcp load-mcp deploy-agent \
       inject-crashloop inject-oom inject-bad-rollout cleanup \
       enable-governance show-governance gateway-ui \
       import-dashboard \
       publish publish-mcp publish-agent registry-ui \
       test demo teardown dashboard

CLUSTER_NAME ?= incident-response-demo

# ============================================================
#  Full Setup (one command to rule them all)
# ============================================================
setup: kind-create install-kagent install-monitoring deploy-workloads build-mcp deploy-agent
	@echo ""
	@echo "============================================"
	@echo "  Setup complete!"
	@echo "============================================"
	@echo "  kagent dashboard:  make dashboard"
	@echo "  Prometheus:        http://localhost:30090"
	@echo "  Grafana:           http://localhost:30030 (admin/admin)"
	@echo ""
	@echo "  Inject faults with:"
	@echo "    make inject-crashloop"
	@echo "    make inject-oom"
	@echo "    make inject-bad-rollout"
	@echo ""
	@echo "  Reset faults with: make cleanup"
	@echo "============================================"

# ============================================================
#  Individual Setup Steps
# ============================================================
kind-create:
	bash demo/setup-kind.sh

install-kagent:
	bash demo/install-kagent.sh

install-monitoring:
	bash demo/install-monitoring.sh

deploy-workloads:
	bash demo/deploy-workloads.sh

build-mcp:
	docker build -t k8s-incident-mcp-server:latest ./custom-mcp-server

load-mcp:
	kind load docker-image k8s-incident-mcp-server:latest --name $(CLUSTER_NAME)

deploy-agent: load-mcp
	kubectl apply -f k8s-manifests/model-config.yaml
	kubectl apply -f k8s-manifests/custom-mcp-server.yaml
	kubectl apply -f k8s-manifests/incident-response-agent.yaml
	@echo "Agent deployed. Use 'make dashboard' to interact with it."

# ============================================================
#  Dashboard
# ============================================================
dashboard:
	@echo "Opening kagent dashboard..."
	kagent dashboard

# ============================================================
#  Fault Injection Scenarios
# ============================================================
inject-crashloop:
	bash demo/fault-injection/crashloop.sh

inject-oom:
	bash demo/fault-injection/oom-killed.sh

inject-bad-rollout:
	bash demo/fault-injection/bad-rollout.sh

cleanup:
	bash demo/fault-injection/cleanup.sh

# ============================================================
#  agentgateway Governance
# ============================================================
enable-governance:
	@echo "Patching agentgateway sidecar with CEL policies + rate limiting..."
	kubectl create configmap incident-response-mcp -n kagent \
		--from-file=local.yaml=agentgateway/config.yaml \
		--dry-run=client -o yaml | kubectl apply -f -
	kubectl delete pod -n kagent -l app.kubernetes.io/name=incident-response-mcp
	@echo "Waiting for MCP server to restart..."
	@sleep 8
	kubectl get pods -n kagent -l app.kubernetes.io/name=incident-response-mcp
	@echo ""
	@echo "agentgateway governance enabled!"
	@echo "  Admin UI:  make gateway-ui"
	@echo "  Full demo: make show-governance"

show-governance:
	bash demo/show-governance.sh

gateway-ui:
	@echo "Admin UI: http://localhost:15000/ui"
	@MCP_POD=$$(kubectl get pods -n kagent -l app.kubernetes.io/name=incident-response-mcp -o jsonpath='{.items[0].metadata.name}'); \
	kubectl port-forward -n kagent "pod/$${MCP_POD}" 15000:15000

# ============================================================
#  Grafana Dashboard
# ============================================================
import-dashboard:
	@echo "Importing Grafana dashboard..."
	curl -s -u admin:admin -X POST \
		-H "Content-Type: application/json" \
		-d @grafana/dashboard.json \
		http://localhost:30030/api/dashboards/db | python3 -c "import json,sys; r=json.load(sys.stdin); print(f'Dashboard imported: http://localhost:30030{r.get(\"url\",\"/d/agentgateway-mcp\")}')"

# ============================================================
#  agentregistry (Publish & Discover)
# ============================================================
publish: publish-mcp publish-agent
	@echo ""
	@echo "Published to agentregistry!"
	@echo "  UI: make registry-ui"
	@echo "  List: arctl mcp list && arctl agent list"

publish-mcp:
	cd custom-mcp-server && arctl mcp publish . \
		--type oci \
		--package-id k8s-incident-mcp-server:1.0.0 \
		--overwrite

publish-agent:
	arctl agent publish . --overwrite

registry-ui:
	@echo "agentregistry UI: http://localhost:12121"
	@open http://localhost:12121 2>/dev/null || echo "Open http://localhost:12121 in your browser"

# ============================================================
#  Testing
# ============================================================
test:
	cd custom-mcp-server && python -m pytest tests/ -v

# ============================================================
#  Teardown
# ============================================================
teardown:
	kind delete cluster --name $(CLUSTER_NAME)
	@echo "Cluster deleted."
