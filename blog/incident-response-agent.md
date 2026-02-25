# Building a Kubernetes Incident Response Agent with kagent, agentgateway, and agentregistry

## The Problem: 3am Alerts and Human Bottlenecks

Every SRE has lived through this: PagerDuty fires at 3am. You SSH into a bastion, run `kubectl get pods`, see a wall of CrashLoopBackOff, and begin the tedious process of checking events, reading logs, correlating with recent deployments, and figuring out what went wrong. This process is repetitive, error-prone when you're half asleep, and depends entirely on tribal knowledge about your specific cluster.

What if an AI agent could handle the first 80% of this workflow — the detection, evidence gathering, and diagnosis — and present you with a clear root cause and recommended remediation before you even finish your coffee?

That's what I built: a **Kubernetes Incident Response Agent** using Solo.io's open-source stack.

## Architecture Overview

The agent is built on three CNCF/Linux Foundation projects:

**kagent** (CNCF Sandbox) is the runtime. It defines AI agents as Kubernetes Custom Resources — declarative YAML that specifies the agent's system prompt, which tools it can access, and which LLM to use. Think of it as "Deployment for AI agents."

**agentgateway** (Linux Foundation) is the security and observability layer. It sits as a proxy between the agent and its tools, enforcing CEL-based access policies, rate limiting, and audit logging. MCP (Model Context Protocol) intentionally omits security — agentgateway fills that gap.

**agentregistry** is the discovery layer. Once the agent and its tools are published, other teams can find, deploy, and configure them from a central catalog.

The architecture looks like this:

```
┌─────────────────────────────────────────────────────────┐
│                   Kind Cluster                           │
│                                                          │
│   ┌──────────────┐                                       │
│   │  kagent       │──── Agent CRD                        │
│   │  controller   │     (system prompt + tools)          │
│   └──────┬───────┘                                       │
│          │                                               │
│   ┌──────▼───────┐      ┌────────────────────────────┐   │
│   │  agentgateway │ ───► │  Built-in Tool Servers      │   │
│   │  (security)   │      │  - Kubernetes (13 tools)    │   │
│   │  - CEL authz  │      │  - Prometheus (6 tools)     │   │
│   │  - rate limit │      │  - Grafana (3 tools)        │   │
│   │  - audit log  │      │  - Helm (3 tools)           │   │
│   └──────┬───────┘      └────────────────────────────┘   │
│          │                                               │
│   ┌──────▼───────┐                                       │
│   │  Custom MCP   │                                       │
│   │  Server        │                                       │
│   │  - classify_severity                                  │
│   │  - lookup_runbook                                     │
│   │  - get_incident_timeline                              │
│   │  - create_incident_report                             │
│   └──────────────┘                                       │
└─────────────────────────────────────────────────────────┘
```

## The Agent Design: 5-Phase SRE Methodology

The heart of this project is the system prompt. It encodes a structured incident response methodology that every SRE follows (whether they realize it or not):

**Phase 1: DETECT** — The agent starts by gathering signals. It checks pod status with `k8s_get_resources`, reads cluster events with `k8s_get_events`, and queries Prometheus for firing alerts. This is the "what's happening?" phase.

**Phase 2: TRIAGE** — Using the custom `classify_severity` tool, the agent assesses blast radius: how many pods are affected, whether it's customer-facing, what the error rate is. It assigns a P1-P4 severity with an SLA and decides urgency.

**Phase 3: DIAGNOSE** — The deep dive. The agent reads pod logs (`k8s_get_pod_logs`), describes resources for event history, inspects YAML configs, and queries Prometheus for CPU/memory trends. It then calls `lookup_runbook` with the observed symptoms to find known solutions from an embedded knowledge base of 15 common Kubernetes failure modes.

**Phase 4: REMEDIATE** — Based on the diagnosis, the agent proposes remediation. For a bad image, it recommends a rollback. For OOMKilled, it suggests increasing memory limits. Critically, the system prompt includes safety rules: never delete resources without approval, never scale to zero, always explain before acting.

**Phase 5: REPORT** — Finally, `create_incident_report` generates a structured markdown report with timeline, root cause, remediation steps, and follow-up actions.

The key insight: **the system prompt is 80% of the agent's quality**. The tools provide capabilities, but the prompt provides judgment.

## Custom MCP Tool Server

kagent ships with excellent built-in tools for Kubernetes, Prometheus, Grafana, and Helm. But incident response has workflows that don't map to raw API calls. I built a lightweight Python MCP server with four tools that fill these gaps:

**classify_severity** — A rule-based decision matrix that takes impact metrics (affected pods, customer-facing boolean, error rate, duration) and returns a P1-P4 classification with justification and SLA. This replaces the on-call engineer's gut feeling with a consistent, documented framework.

**lookup_runbook** — Matches observed symptoms against 15 embedded runbooks covering CrashLoopBackOff (image pull, application error, probe misconfiguration), OOMKilled (memory limits, JVM heap), failed rollouts (readiness probes, missing ConfigMaps, resource quotas), pending pods, and networking issues. Each runbook includes ordered remediation steps and escalation criteria.

**get_incident_timeline** — Takes raw events from kubectl, Prometheus, and application logs, then sorts, deduplicates, and annotates them into a coherent chronological timeline. Identifies key events (errors/critical) and detects phase transitions.

**create_incident_report** — Generates a structured markdown report following the standard SRE incident template. Includes: metadata, summary, affected resources, timeline, root cause, remediation steps, and follow-up action items.

The server is built with Python's `FastMCP` decorator API — each tool is a simple function with type hints that FastMCP automatically converts into MCP tool definitions.

## Security with agentgateway

Here's where it gets interesting. An AI agent with write access to your Kubernetes cluster is powerful — and dangerous. agentgateway provides the governance layer.

**How it's deployed:** When you create an `MCPServer` CRD, kagent's kmcp controller automatically injects agentgateway as a sidecar into the MCP server pod. It copies the agentgateway binary via an init container, then runs it as the pod's entrypoint. agentgateway spawns the Python MCP server via stdio and exposes it as Streamable HTTP on port 3000. This means agentgateway is in the request path for every tool call — zero code changes required.

The default sidecar config is bare-bones (just routing). I enhanced it with security policies by patching the ConfigMap that kmcp generates:

**CEL-based tool authorization** — I use an explicit allowlist approach. Only tools listed in CEL rules are visible to the agent. Unlisted tools are automatically filtered from `list_tools` responses — the agent cannot see them.

```yaml
mcpAuthorization:
  rules:
    - 'mcp.tool.name == "create_incident_report"'
    - 'mcp.tool.name == "lookup_runbook"'
    - 'mcp.tool.name == "classify_severity"'
    - 'mcp.tool.name == "get_incident_timeline"'
    # Any new tool added to the MCP server is BLOCKED by default
```

**Rate limiting** — Token bucket algorithm: 30 requests/second burst capacity, refilling at 1 request/second. This prevents the classic failure mode where an LLM enters a retry loop and makes thousands of API calls.

```yaml
localRateLimit:
  - maxTokens: 30
    tokensPerFill: 1
    fillInterval: 1s
    type: requests
```

**Observability** — agentgateway exposes an admin UI at port 15000 showing active listeners, connected targets, and session activity. Prometheus metrics at port 15020 track `tool_calls_total`, `list_calls_total`, and `tool_call_errors`. Structured logging adds MCP-aware fields (`mcp.method`, `mcp.target`, `mcp.resource.name`) to every request log line.

This is exactly what agentgateway was built for: the security and observability that MCP intentionally left as an exercise for the implementer.

## Demo: CrashLoopBackOff

Here's how the agent handles a real scenario:

**1. Inject the fault:**
```bash
make inject-crashloop
# Sets nginx image to nginx:DOES-NOT-EXIST-99
```

**2. Ask the agent:**
> "There seem to be issues with the nginx-web deployment in the demo-apps namespace. Can you investigate?"

**3. The agent responds (abbreviated):**

> **PHASE 1: DETECT**
> Checking pod status in demo-apps namespace...
> Found 3 pods in ImagePullBackOff state for deployment/nginx-web.
> Events show: "Failed to pull image nginx:DOES-NOT-EXIST-99"
>
> **PHASE 2: TRIAGE**
> Severity: **P2** (High) — 100% of nginx-web pods affected, service is customer-facing
> Response SLA: 30 minutes
>
> **PHASE 3: DIAGNOSE**
> Root cause: Image tag `nginx:DOES-NOT-EXIST-99` does not exist in Docker Hub.
> Runbook RB-001 (CrashLoopBackOff — Image Pull Failure) matched with 85% confidence.
> Recommended: Rollback to previous revision.
>
> **PHASE 4: REMEDIATE**
> I recommend rolling back the deployment. Shall I proceed?
>
> **PHASE 5: REPORT**
> [Generated incident report with full timeline]

The entire investigation takes under 60 seconds. A human would need 5-15 minutes for the same workflow.

## Lessons Learned

**The system prompt is the product.** I spent more time crafting the 5-phase methodology in the system prompt than writing all the Python code combined. The prompt determines whether the agent investigates methodically or thrashes randomly.

**Maximize built-in tools.** kagent ships with 137 tools. I only needed 4 custom ones. Resisting the urge to rebuild Kubernetes tooling from scratch kept the project focused and the demo polished.

**agentgateway fills a real gap.** Without it, an autonomous agent with `kubectl` access is a security incident waiting to happen. The CEL allowlist approach — where unlisted tools are invisible — is elegant and safe by default.

**Kubernetes-native is the right abstraction.** Defining agents as CRDs means they get all the K8s primitives for free: namespacing, RBAC, GitOps, rollback via `kubectl rollout undo`. The agent is managed the same way as every other workload.

## What's Next

This is a foundation. Future improvements:
- **Slack/PagerDuty integration** — Trigger the agent from an alert and post results back to incident channels
- **Learning from past incidents** — Use kagent's Memory CRD with a vector database to recall similar past incidents
- **Multi-cluster support** — Investigate incidents across fleet of clusters
- **Automated remediation mode** — For P3/P4 incidents, allow fully autonomous remediation with predefined playbooks

The full source code, including the custom MCP server, all Kubernetes manifests, fault injection scripts, and agentgateway configuration, is available on GitHub.

---

*Built for the Solo.io AI Hackathon 2026 using kagent, agentgateway, and agentregistry.*
