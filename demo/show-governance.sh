#!/bin/bash
# Show agentgateway governance features
# Demonstrates: CEL authorization, rate limiting, admin UI, metrics

set -uo pipefail

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
RED='\033[0;31m'
NC='\033[0m'

# Kill any stale port-forwards on our ports
for port in 15000 15020; do
    pid=$(lsof -ti :"${port}" 2>/dev/null || true)
    [ -n "${pid}" ] && kill "${pid}" 2>/dev/null || true
done
sleep 1

MCP_POD=$(kubectl get pods -n kagent -l app.kubernetes.io/name=incident-response-mcp -o jsonpath='{.items[0].metadata.name}')

echo -e "${CYAN}=== agentgateway Governance Demo ===${NC}\n"

# 1. Show active config
echo -e "${GREEN}1. Active Security Configuration${NC}"
echo "   agentgateway sidecar is running inside pod: ${MCP_POD}"
echo ""
echo "   Policies applied:"
echo "   - CEL Authorization: allowlist of 4 custom tools"
echo "   - Rate Limiting: 30 req/s burst (token bucket)"
echo "   - Structured Logging: MCP-aware request logs"
echo ""

# 2. Show agentgateway logs with tool calls
echo -e "${GREEN}2. Request Logs (showing MCP tool calls flowing through gateway)${NC}"
kubectl logs -n kagent "${MCP_POD}" --tail=15 2>/dev/null | grep -E "(request|ListTools|CallTool|Processing)" || echo "   (no recent tool calls — run a scenario first)"
echo ""

# 3. Show Prometheus metrics
echo -e "${GREEN}3. Prometheus Metrics${NC}"
kubectl port-forward -n kagent "pod/${MCP_POD}" 15020:15020 &>/dev/null &
PF_METRICS_PID=$!
sleep 3

METRICS=$(curl -s --max-time 5 http://localhost:15020/metrics 2>/dev/null || echo "")
if [ -n "${METRICS}" ]; then
    echo "   Tool calls total:"
    echo "${METRICS}" | grep "^tool_calls" || echo "     (none yet — run a scenario first)"
    echo ""
    echo "   List calls total:"
    echo "${METRICS}" | grep "^list_calls" || echo "     (none yet)"
else
    echo "   (metrics endpoint not ready yet)"
fi
echo ""

kill ${PF_METRICS_PID} 2>/dev/null || true
sleep 1

# 4. Show admin UI
echo -e "${GREEN}4. Admin UI${NC}"
kubectl port-forward -n kagent "pod/${MCP_POD}" 15000:15000 &>/dev/null &
PF_ADMIN_PID=$!
sleep 3

STATUS=$(curl -s --max-time 5 -o /dev/null -w "%{http_code}" http://localhost:15000/ui 2>/dev/null || echo "000")
if [ "${STATUS}" = "200" ]; then
    echo -e "   ${GREEN}Admin UI is live at: http://localhost:15000/ui${NC}"
    echo "   Open in browser to see:"
    echo "   - Active listeners and routes"
    echo "   - Connected MCP server targets"
    echo "   - Session activity"
else
    echo -e "   ${RED}Admin UI not responding (status: ${STATUS})${NC}"
    echo "   Try: make gateway-ui"
fi
echo ""

# 5. Explain what's blocked
echo -e "${GREEN}5. Blocked Tools (CEL Allowlist)${NC}"
echo -e "   ${GREEN}ALLOWED:${NC}"
echo "     ✓ create_incident_report"
echo "     ✓ lookup_runbook"
echo "     ✓ classify_severity"
echo "     ✓ get_incident_timeline"
echo ""
echo -e "   ${RED}BLOCKED (invisible to agent):${NC}"
echo "     ✗ Any tool not in the allowlist"
echo "     ✗ New tools added to MCP server are blocked by default"
echo ""

echo -e "${YELLOW}Tip: Run 'make inject-crashloop' and chat with the agent to see tool calls${NC}"
echo -e "${YELLOW}     flow through the gateway logs.${NC}"
echo ""
echo -e "${CYAN}Admin UI: http://localhost:15000/ui${NC}"
echo -e "${CYAN}Metrics:  curl http://localhost:15020/metrics${NC}"
echo ""
echo "Press Ctrl+C to stop port-forwards"

trap "kill ${PF_ADMIN_PID} 2>/dev/null; exit 0" INT TERM
wait ${PF_ADMIN_PID} 2>/dev/null
