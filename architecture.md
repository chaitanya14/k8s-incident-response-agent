# Architecture — K8s Incident Response Agent

## Full System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                             │
│   USER                              OPENAI API                     AGENTREGISTRY            │
│   ┌──────────┐                      ┌──────────┐                   ┌──────────────┐         │
│   │  kagent   │                      │  GPT-4o  │                   │  aregistry   │         │
│   │ dashboard │                      │          │                   │  :12121      │         │
│   │ :8082    │                      └────▲─────┘                   │              │         │
│   └────┬─────┘                           │                         │  MCP Server  │         │
│        │                                 │  LLM calls              │  + Agent     │         │
│        │ chat                            │                         │  published   │         │
│        │                                 │                         └──────────────┘         │
│        │                                 │                                                   │
╞════════╪═════════════════════════════════╪═══════════════════════════════════════════════════╡
│        │              Kind Cluster: incident-response-demo                                   │
│        │              (1 control-plane + 2 workers)                                          │
│        │                                                                                     │
│  ┌─────┼─────────────────────────────────────────────────────────────────────────────────┐   │
│  │     │                        NAMESPACE: kagent                                        │   │
│  │     │                                                                                 │   │
│  │     │    ┌───────────────────────────────────────────────────────────┐                 │   │
│  │     │    │               kagent Controller                          │                 │   │
│  │     │    │                                                          │                 │   │
│  │     │    │   Manages: Agent CRDs, ModelConfig, MCPServer CRDs       │                 │   │
│  │     │    │   Injects: agentgateway sidecar via kmcp                 │                 │   │
│  │     │    └──────────┬────────────────────────┬──────────────────────┘                 │   │
│  │     │               │                        │                                        │   │
│  │     ▼               ▼                        ▼                                        │   │
│  │  ┌────────────────────────┐   ┌─────────────────────────────────────────────────┐     │   │
│  │  │   Agent CRD            │   │   ModelConfig CRD                               │     │   │
│  │  │   incident-response-   │   │   default-model-config                          │     │   │
│  │  │   agent                │   │                                                 │     │   │
│  │  │                        │   │   provider: OpenAI                              │     │   │
│  │  │   5-Phase SRE          │   │   model: gpt-4o                                │     │   │
│  │  │   Methodology:         │   │   secret: kagent-openai                         │     │   │
│  │  │   1. DETECT            │   └─────────────────────────────────────────────────┘     │   │
│  │  │   2. TRIAGE            │                                                           │   │
│  │  │   3. DIAGNOSE          │                                                           │   │
│  │  │   4. REMEDIATE         │   ┌─────────────────────────────────────────────────┐     │   │
│  │  │   5. REPORT            │   │   Built-in Tool Server (RemoteMCPServer)        │     │   │
│  │  │                        │   │   kagent-tool-server                             │     │   │
│  │  │   29 tools total       │   │                                                 │     │   │
│  │  │   (25 built-in +       ├──►│   Kubernetes (13 tools)                         │     │   │
│  │  │    4 custom)           │   │     get_pod_logs, get_events, get_resources,     │     │   │
│  │  │                        │   │     describe_resource, get_resource_yaml,        │     │   │
│  │  │                        │   │     rollout, scale, patch_resource ...           │     │   │
│  │  │                        │   │                                                 │     │   │
│  │  │                        │   │   Prometheus (6 tools)                          │     │   │
│  │  │                        │   │     alerts, query, query_range,                 │     │   │
│  │  │                        │   │     generate_promql, rules, targets             │     │   │
│  │  │                        │   │                                                 │     │   │
│  │  │                        │   │   Grafana (3 tools)                             │     │   │
│  │  │                        │   │     dashboard, datasource, alert management     │     │   │
│  │  │                        │   │                                                 │     │   │
│  │  │                        │   │   Helm (3 tools)                                │     │   │
│  │  │                        │   │     get_release, list_releases, upgrade         │     │   │
│  │  └───────────┬────────────┘   └───────────────────┬─────────────────────────────┘     │   │
│  │              │                                    │                                    │   │
│  │              │  MCP (stdio→HTTP)                  │  queries                           │   │
│  │              ▼                                    │                                    │   │
│  │  ┌───────────────────────────────────────────┐    │                                    │   │
│  │  │   MCPServer Pod: incident-response-mcp    │    │                                    │   │
│  │  │                                           │    │                                    │   │
│  │  │  ┌─────────────────────────────────────┐  │    │                                    │   │
│  │  │  │  agentgateway sidecar               │  │    │                                    │   │
│  │  │  │  (cr.agentgateway.dev:0.12.0)       │  │    │                                    │   │
│  │  │  │                                     │  │    │                                    │   │
│  │  │  │  :3000  Streamable HTTP proxy ◄─────┼──┘    │                                    │   │
│  │  │  │  :15000 Admin UI                    │  │    │                                    │   │
│  │  │  │  :15020 Prometheus metrics          │  │    │                                    │   │
│  │  │  │  :15021 Health check                │  │    │                                    │   │
│  │  │  │                                     │  │    │                                    │   │
│  │  │  │  ┌───────────────────────────────┐  │  │    │                                    │   │
│  │  │  │  │  SECURITY POLICIES            │  │  │    │                                    │   │
│  │  │  │  │                               │  │  │    │                                    │   │
│  │  │  │  │  CEL Authorization:           │  │  │    │                                    │   │
│  │  │  │  │  ✅ classify_severity         │  │  │    │                                    │   │
│  │  │  │  │  ✅ lookup_runbook            │  │  │    │                                    │   │
│  │  │  │  │  ✅ get_incident_timeline     │  │  │    │                                    │   │
│  │  │  │  │  ✅ create_incident_report    │  │  │    │                                    │   │
│  │  │  │  │  ❌ * (blocked by default)    │  │  │    │                                    │   │
│  │  │  │  │                               │  │  │    │                                    │   │
│  │  │  │  │  Rate Limit:                  │  │  │    │                                    │   │
│  │  │  │  │  30 req/s burst               │  │  │    │                                    │   │
│  │  │  │  │  1 req/s refill               │  │  │    │                                    │   │
│  │  │  │  └───────────────────────────────┘  │  │    │                                    │   │
│  │  │  │             │                       │  │    │                                    │   │
│  │  │  │             │ stdio                 │  │    │                                    │   │
│  │  │  │             ▼                       │  │    │                                    │   │
│  │  │  │  ┌───────────────────────────────┐  │  │    │                                    │   │
│  │  │  │  │  Custom MCP Server (Python)   │  │  │    │                                    │   │
│  │  │  │  │  FastMCP · k8s-incident-mcp   │  │  │    │                                    │   │
│  │  │  │  │                               │  │  │    │                                    │   │
│  │  │  │  │  classify_severity()          │  │  │    │                                    │   │
│  │  │  │  │  lookup_runbook()             │  │  │    │                                    │   │
│  │  │  │  │  get_incident_timeline()      │  │  │    │                                    │   │
│  │  │  │  │  create_incident_report()     │  │  │    │                                    │   │
│  │  │  │  │                               │  │  │    │                                    │   │
│  │  │  │  │  📁 runbooks.json (15 entries)│  │  │    │                                    │   │
│  │  │  │  └───────────────────────────────┘  │  │    │                                    │   │
│  │  │  └─────────────────────────────────────┘  │    │                                    │   │
│  │  └───────────────────────────────────────────┘    │                                    │   │
│  │                                                   │                                    │   │
│  └───────────────────────────────────────────────────┼────────────────────────────────────┘   │
│                                                      │                                       │
│  ┌───────────────────────────────────────────────────┼────────────────────────────────────┐   │
│  │                        NAMESPACE: monitoring      │                                    │   │
│  │                                                   │                                    │   │
│  │  ┌────────────────────────────┐   ┌───────────────┴──────────────────┐                 │   │
│  │  │  Prometheus                │   │  Grafana                         │                 │   │
│  │  │  :30090 (NodePort)         │   │  :30030 (NodePort)               │                 │   │
│  │  │                            │   │  admin / admin                   │                 │   │
│  │  │  - K8s cluster metrics     │   │                                  │                 │   │
│  │  │  - Pod CPU/memory          │◄──┤  - agentgateway dashboard        │                 │   │
│  │  │  - agentgateway metrics:   │   │    (30 panels, 6 rows)           │                 │   │
│  │  │    tool_calls_total        │   │  - Tool calls by name            │                 │   │
│  │  │    list_calls_total        │   │  - Allowed vs blocked            │                 │   │
│  │  │    tool_call_errors        │   │  - Rate limit tracking           │                 │   │
│  │  └────────────────────────────┘   └──────────────────────────────────┘                 │   │
│  │                                                                                        │   │
│  └────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                               │
│  ┌────────────────────────────────────────────────────────────────────────────────────────┐   │
│  │                        NAMESPACE: demo-apps                                            │   │
│  │                                                                                        │   │
│  │  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────────┐                  │   │
│  │  │  nginx-web        │  │  frontend-app    │  │  leaky-app           │                  │   │
│  │  │  3 replicas       │  │  3 replicas      │  │  2 replicas          │                  │   │
│  │  │  nginx:1.25       │  │  nginx:1.25      │  │  python:3.11-slim    │                  │   │
│  │  │  :80              │  │  :80             │  │  :8080               │                  │   │
│  │  │                   │  │                  │  │                      │                  │   │
│  │  │  Fault scenarios: │  │  Fault scenario: │  │  Fault scenario:     │                  │   │
│  │  │  CrashLoopBackOff │  │  Bad Rollout     │  │  OOMKilled           │                  │   │
│  │  │  (bad image tag)  │  │  (bad probe)     │  │  (memory exhaust)    │                  │   │
│  │  └──────────────────┘  └──────────────────┘  └──────────────────────┘                  │   │
│  │                                                                                        │   │
│  │  Total: 8 pods (3 + 3 + 2) — targets for incident response investigation              │   │
│  │                                                                                        │   │
│  └────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                               │
╞═══════════════════════════════════════════════════════════════════════════════════════════════╡
│                                                                                               │
│   Kind Cluster Nodes:  1 control-plane + 2 workers                                            │
│   NodePort Mappings:   30080 (reserved) · 30090 (Prometheus) · 30030 (Grafana)                │
│   Port-Forwards:       15000 (gateway admin UI) · 8082 (kagent dashboard)                     │
│                                                                                               │
└───────────────────────────────────────────────────────────────────────────────────────────────┘
```

## Data Flow: Incident Response

```
  USER: "Investigate nginx issues in demo-apps"
    │
    ▼
┌──────────────┐    LLM Call     ┌──────────────┐
│ kagent       ├────────────────►│ OpenAI       │
│ dashboard    │◄────────────────┤ GPT-4o       │
│ :8082        │   tool decisions│              │
└──────┬───────┘                 └──────────────┘
       │
       │ Phase 1: DETECT
       ├──► k8s_get_events(namespace=demo-apps)
       ├──► k8s_get_resources(kind=pods, namespace=demo-apps)
       ├──► prometheus_alerts()
       │
       │ Phase 2: TRIAGE
       ├──► classify_severity ──► agentgateway ──[CEL: ✅]──► Custom MCP Server
       │
       │ Phase 3: DIAGNOSE
       ├──► k8s_get_pod_logs(pod=nginx-web-xxx)
       ├──► k8s_describe_resource(deployment/nginx-web)
       ├──► prometheus_query("kube_pod_container_status_restarts_total")
       ├──► lookup_runbook ──► agentgateway ──[CEL: ✅]──► Custom MCP Server
       ├──► get_incident_timeline ──► agentgateway ──[CEL: ✅]──► Custom MCP Server
       │
       │ Phase 4: REMEDIATE
       ├──► k8s_rollout(action=undo, deployment=nginx-web)
       │
       │ Phase 5: REPORT
       └──► create_incident_report ──► agentgateway ──[CEL: ✅]──► Custom MCP Server
```

## Standalone Gateway Option (centralized proxy for all tool servers)

```
                                  ┌───────────────────────────────────────────┐
                                  │  agentgateway-proxy (Deployment)          │
                                  │                                           │
Agent CRD ──────────────────────► │  :3000   Streamable HTTP                  │
                                  │  :15000  Admin UI                         │
                                  │  :15020  Prometheus metrics               │
                                  │                                           │
                                  │  CEL Policies:                            │
                                  │  ✅ k8s_get_*   (read-only K8s)          │
                                  │  ✅ k8s_describe_*, k8s_check_*          │
                                  │  ✅ k8s_rollout, k8s_scale, k8s_patch    │
                                  │  ✅ prometheus_*, grafana_*              │
                                  │  ✅ helm_get_release, helm_list, upgrade │
                                  │  ✅ 4 custom incident tools              │
                                  │  ❌ k8s_delete_resource                  │
                                  │  ❌ k8s_execute_command                  │
                                  │  ❌ k8s_apply_manifest                   │
                                  │  ❌ helm_uninstall                       │
                                  │                                           │
                                  │           │                               │
                                  └───────────┼───────────────────────────────┘
                                              │
                                              ▼
                                  ┌───────────────────────────────────────────┐
                                  │  kagent-tools.kagent:8084/mcp             │
                                  │  (all built-in + custom tool servers)     │
                                  └───────────────────────────────────────────┘
```

## Tool Inventory (29 total)

```
┌──────────────────────────────────────────────────────────────────────────┐
│  BUILT-IN (25 tools via kagent-tool-server)                              │
│                                                                          │
│  Kubernetes — Investigation (8)      Kubernetes — Remediation (5)        │
│  ├─ k8s_get_pod_logs                 ├─ k8s_rollout                      │
│  ├─ k8s_get_events                   ├─ k8s_scale                        │
│  ├─ k8s_get_resources                ├─ k8s_patch_resource               │
│  ├─ k8s_describe_resource            ├─ k8s_label_resource               │
│  ├─ k8s_get_resource_yaml            └─ k8s_annotate_resource            │
│  ├─ k8s_get_available_api_resources                                      │
│  ├─ k8s_get_cluster_configuration    Grafana (3)                         │
│  └─ k8s_check_service_connectivity   ├─ grafana_dashboard_management     │
│                                      ├─ grafana_datasource_management    │
│  Prometheus (6)                      └─ grafana_alert_management         │
│  ├─ prometheus_alerts                                                    │
│  ├─ prometheus_query                 Helm (3)                            │
│  ├─ prometheus_query_range           ├─ helm_get_release                 │
│  ├─ prometheus_generate_promql       ├─ helm_list_releases               │
│  ├─ prometheus_rules                 └─ helm_upgrade                     │
│  └─ prometheus_targets                                                   │
│                                                                          │
├──────────────────────────────────────────────────────────────────────────┤
│  CUSTOM (4 tools via incident-response-mcp)                              │
│                                                                          │
│  ├─ classify_severity          P1-P4 based on blast radius + impact      │
│  ├─ lookup_runbook             Match symptoms → 15 embedded runbooks     │
│  ├─ get_incident_timeline      Sort + deduplicate + annotate events      │
│  └─ create_incident_report     Structured markdown SRE report            │
│                                                                          │
│  Protected by agentgateway: CEL allowlist + 30 req/s rate limit          │
└──────────────────────────────────────────────────────────────────────────┘
```
