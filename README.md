# K8s Incident Response Agent

A Kubernetes-native AI agent that acts as an SRE first responder — automatically detecting, triaging, diagnosing, remediating, and reporting cluster incidents using a structured 5-phase methodology.

Built with [kagent](https://kagent.dev) (CNCF Sandbox), secured with [agentgateway](https://agentgateway.dev) (Linux Foundation), and discoverable via [agentregistry](https://aregistry.ai).

## Screenshots

**kagent Dashboard — Agent List:**

![kagent Dashboard](screenshots/kagent-dashboard.png)

**kagent — Agent Chat with Tools:**

![kagent Agent Chat](screenshots/kagent-agent-chat.png)

**Grafana Dashboard — Agent Ecosystem + MCP Traffic:**

![Grafana Dashboard Overview](screenshots/grafana-dashboard-overview.png)

**agentgateway — CEL Tool Authorization + Security Policies:**

![Grafana Security Policies](screenshots/grafana-security-policies.png)

**agentgateway — Tool Call Tracking (Allowed vs Blocked):**

![Grafana Tool Calls](screenshots/grafana-tool-calls.png)

**agentgateway Admin UI:**

![agentgateway Admin UI](screenshots/agentgateway-admin-ui.png)

**Prometheus — Scraping agentgateway Metrics:**

![Prometheus Targets](screenshots/prometheus-targets.png)

## How It Works

The agent follows a structured SRE incident response methodology:

```
DETECT  -->  TRIAGE  -->  DIAGNOSE  -->  REMEDIATE  -->  REPORT
  |            |             |              |              |
  |  Check     |  Classify   |  Deep-dive   |  Rollback/   |  Generate
  |  pods,     |  severity   |  logs,       |  scale/      |  incident
  |  events,   |  (P1-P4)    |  metrics,    |  patch       |  report
  |  alerts    |             |  runbooks    |              |
```

### Tools Used

| Source | Tools | Purpose |
|--------|-------|---------|
| **kagent built-in** | 13 Kubernetes tools | Pod logs, events, describe, rollout, scale |
| **kagent built-in** | 6 Prometheus tools | Alerts, PromQL queries, metric trends |
| **kagent built-in** | 3 Grafana tools | Dashboard queries, alert management |
| **kagent built-in** | 3 Helm tools | Release status, rollback |
| **Custom MCP server** | 4 incident tools | Severity classification, runbook lookup, timeline, reporting |

## Quick Start

### Prerequisites

- [Kind](https://kind.sigs.k8s.io/) (Kubernetes in Docker)
- [kubectl](https://kubernetes.io/docs/tasks/tools/)
- [Helm](https://helm.sh/docs/intro/install/)
- [kagent CLI](https://kagent.dev/docs/kagent/getting-started/installation)
- [Docker](https://docs.docker.com/get-docker/)
- An OpenAI API key (set as `OPENAI_API_KEY` env var)

### One-Command Setup

```bash
export OPENAI_API_KEY="your-key-here"
make setup
```

This creates a Kind cluster, installs kagent + Prometheus + Grafana, deploys sample workloads, builds the custom MCP server, and deploys the incident response agent.

### Run a Demo

```bash
# Open the kagent dashboard
make dashboard

# In another terminal, inject a fault:
make inject-crashloop    # Scenario 1: CrashLoopBackOff
make inject-oom          # Scenario 2: OOMKilled
make inject-bad-rollout  # Scenario 3: Failed deployment rollout

# Ask the agent to investigate in the kagent UI chat
# Reset everything:
make cleanup
```

### Demo Scenarios

**Scenario 1: CrashLoopBackOff**
- Injects a non-existent image tag on the nginx deployment
- Agent detects ImagePullBackOff via events, diagnoses the bad image, looks up runbook, recommends rollback

**Scenario 2: OOMKilled**
- Replaces a container command with a memory-consuming script
- Agent detects OOMKilled status, checks memory limits, queries Prometheus metrics, recommends resource increase

**Scenario 3: Failed Rollout**
- Pushes a bad readiness probe config that causes new pods to never become ready
- Agent detects stalled rollout, diagnoses probe failure, recommends rollback

## Project Structure

```
k8s-incident-response-agent/
├── custom-mcp-server/          # Python FastMCP server with 4 incident response tools
│   ├── src/
│   │   ├── server.py           # MCP server entrypoint
│   │   ├── tools/              # Tool implementations
│   │   └── data/runbooks.json  # 15 embedded runbook entries
│   └── tests/                  # 21 unit tests
├── k8s-manifests/              # Kubernetes CRD definitions
│   ├── incident-response-agent.yaml  # Agent CRD with system prompt
│   ├── model-config.yaml       # LLM configuration
│   ├── custom-mcp-server.yaml  # MCPServer CRD
│   └── sample-workloads/       # Demo nginx, leaky-app, frontend
├── agentgateway/               # Gateway config with CEL security policies
├── grafana/                    # Grafana dashboard JSON (import with make import-dashboard)
├── screenshots/                # UI screenshots for documentation
├── demo/                       # Setup scripts + fault injection
├── blog/                       # Hackathon blog post
└── architecture.md             # Full system architecture diagram
```

## Custom MCP Tools

| Tool | Description |
|------|-------------|
| `classify_severity` | Classifies P1-P4 severity based on blast radius, customer impact, error rate, duration |
| `lookup_runbook` | Matches observed symptoms against 15 embedded runbooks for common K8s failure modes |
| `get_incident_timeline` | Creates sorted, deduplicated event timelines with phase annotations |
| `create_incident_report` | Generates structured markdown incident reports following SRE templates |

## Security with agentgateway

agentgateway is automatically injected as a sidecar into the custom MCP server pod by kmcp. We enhance the default config with security policies:

```bash
# Enable CEL authorization + rate limiting on the MCP server
make enable-governance

# View the admin UI
make gateway-ui
# Open http://localhost:15000/ui

# Full governance demo (logs, metrics, admin UI)
make show-governance
```

**What's enforced:**

- **CEL-based tool authorization** — Allowlist of 4 custom tools; any new tools added to the MCP server are blocked by default
- **Rate limiting** — 30 req/s burst (token bucket, 1 req/s refill) prevents runaway agent loops
- **Structured logging** — MCP-aware request logs with `mcp.method`, `mcp.target`, `mcp.resource.name`
- **Admin UI** — Real-time view of listeners, targets, and sessions at port 15000
- **Prometheus metrics** — `tool_calls_total`, `list_calls_total`, `tool_call_errors` at port 15020

**Architecture (standalone deployment for all tool servers):**

A [standalone-gateway.yaml](agentgateway/standalone-gateway.yaml) manifest is also provided showing how to deploy agentgateway as a centralized proxy for all tool servers with CEL policies blocking dangerous tools (`k8s_delete_resource`, `k8s_execute_command`, `k8s_apply_manifest`).

## Discovery with agentregistry

Both the custom MCP server and the agent are published to [agentregistry](https://aregistry.ai) for discovery and reuse:

```bash
# Install arctl
curl -fsSL https://raw.githubusercontent.com/agentregistry-dev/agentregistry/main/scripts/get-arctl | bash

# Publish both artifacts
make publish

# Browse the registry UI
make registry-ui
```

```
$ arctl mcp list
NAME                                 VERSION   TYPE   DEPLOYED
supermario/k8s-incident-mcp-server   1.0.0     oci    False

$ arctl agent list
NAME                       VERSION   FRAMEWORK   LANGUAGE   PROVIDER   MODEL
k8sIncidentResponseAgent   latest    kagent      python     openai     gpt-4o
```

## Running Tests

```bash
make test
```

## Teardown

```bash
make teardown
```

## License

Apache 2.0 — see [LICENSE](LICENSE).
