import json


def classify_severity(
    affected_pods: int,
    total_pods: int,
    is_customer_facing: bool,
    error_rate_percent: float = 0.0,
    duration_minutes: int = 0,
    has_data_loss: bool = False,
    affected_namespaces: list[str] | None = None,
) -> str:
    """Classify incident severity (P1-P4) based on impact assessment.

    Uses a rule-based decision matrix considering blast radius, customer impact,
    error rates, and duration to recommend an incident priority level following
    SRE best practices. Call this during the TRIAGE phase after gathering initial
    signals about the scope of the incident.
    """
    affected_namespaces = affected_namespaces or []
    impact_ratio = affected_pods / max(total_pods, 1)

    # P1: Critical
    if (
        has_data_loss
        or (is_customer_facing and impact_ratio > 0.5)
        or error_rate_percent > 50
        or (is_customer_facing and error_rate_percent > 30 and duration_minutes > 15)
    ):
        severity = "P1"
        response_sla = "15 minutes"
        escalation_required = True
        description = "Critical incident requiring immediate response"
        notification_channels = ["pagerduty", "slack-incidents", "email-oncall"]

    # P2: High
    elif (
        (is_customer_facing and impact_ratio > 0.25)
        or error_rate_percent > 25
        or (is_customer_facing and duration_minutes > 30)
        or (impact_ratio > 0.5 and not is_customer_facing)
    ):
        severity = "P2"
        response_sla = "30 minutes"
        escalation_required = True
        description = "High-severity incident with significant impact"
        notification_channels = ["slack-incidents", "email-oncall"]

    # P3: Medium
    elif (
        (impact_ratio > 0.1)
        or (is_customer_facing and affected_pods > 0)
        or len(affected_namespaces) > 1
        or error_rate_percent > 5
    ):
        severity = "P3"
        response_sla = "4 hours"
        escalation_required = False
        description = "Medium-severity incident with limited impact"
        notification_channels = ["slack-incidents"]

    # P4: Low
    else:
        severity = "P4"
        response_sla = "24 hours"
        escalation_required = False
        description = "Low-severity incident — informational"
        notification_channels = ["slack-monitoring"]

    result = {
        "severity": severity,
        "description": description,
        "justification": {
            "impact_ratio": f"{impact_ratio:.1%} of pods affected ({affected_pods}/{total_pods})",
            "customer_facing": is_customer_facing,
            "error_rate": f"{error_rate_percent}%",
            "duration": f"{duration_minutes} minutes",
            "data_loss": has_data_loss,
            "namespaces_affected": affected_namespaces or ["unknown"],
        },
        "response_sla": response_sla,
        "escalation_required": escalation_required,
        "notification_channels": notification_channels,
    }

    return json.dumps(result, indent=2)
