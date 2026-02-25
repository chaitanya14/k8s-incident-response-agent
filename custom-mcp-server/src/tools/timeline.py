import json
from datetime import datetime


def get_incident_timeline(
    events: list[dict],
    start_time: str = "",
    end_time: str = "",
) -> str:
    """Create an ordered, deduplicated timeline of events for incident analysis.

    Takes raw event data collected from kubectl events, pod logs, Prometheus alerts,
    and other sources, then produces a chronologically sorted timeline with severity
    annotations. Useful during the DIAGNOSE phase for root cause analysis and during
    the REPORT phase for post-incident review.

    Each event in the list should have: 'timestamp' (ISO8601 string), 'source'
    (e.g., 'kubernetes', 'prometheus', 'application'), 'message' (description),
    and optionally 'severity' ('info', 'warning', 'error', 'critical').
    """
    if not events:
        return json.dumps({"error": "No events provided", "timeline": []})

    # Normalize events
    normalized = []
    for event in events:
        timestamp = event.get("timestamp", "")
        source = event.get("source", "unknown")
        message = event.get("message", "")
        severity = event.get("severity", "info").lower()

        if severity not in ("info", "warning", "error", "critical"):
            severity = "info"

        normalized.append(
            {
                "timestamp": timestamp,
                "source": source,
                "message": message,
                "severity": severity,
            }
        )

    # Sort by timestamp
    normalized.sort(key=lambda e: e["timestamp"])

    # Apply time filters
    if start_time:
        normalized = [e for e in normalized if e["timestamp"] >= start_time]
    if end_time:
        normalized = [e for e in normalized if e["timestamp"] <= end_time]

    # Deduplicate consecutive identical messages from same source
    deduped = []
    for event in normalized:
        if deduped and deduped[-1]["message"] == event["message"] and deduped[-1]["source"] == event["source"]:
            continue
        deduped.append(event)

    # Identify key events (errors and critical)
    key_events = [e for e in deduped if e["severity"] in ("error", "critical")]

    # Calculate duration
    duration = ""
    if len(deduped) >= 2:
        try:
            first = datetime.fromisoformat(deduped[0]["timestamp"].replace("Z", "+00:00"))
            last = datetime.fromisoformat(deduped[-1]["timestamp"].replace("Z", "+00:00"))
            delta = last - first
            minutes = int(delta.total_seconds() / 60)
            duration = f"{minutes} minutes" if minutes > 0 else f"{int(delta.total_seconds())} seconds"
        except (ValueError, TypeError):
            duration = "unknown"

    # Detect phase transitions based on event patterns
    phases = []
    for event in deduped:
        msg_lower = event["message"].lower()
        if any(kw in msg_lower for kw in ["alert", "firing", "unhealthy", "failed", "error"]):
            if not phases or phases[-1]["phase"] != "detect":
                phases.append({"phase": "detect", "timestamp": event["timestamp"]})
        elif any(kw in msg_lower for kw in ["investigating", "checking", "querying", "logs"]):
            if not phases or phases[-1]["phase"] != "diagnose":
                phases.append({"phase": "diagnose", "timestamp": event["timestamp"]})
        elif any(kw in msg_lower for kw in ["rollback", "scale", "patch", "restart", "remediat"]):
            if not phases or phases[-1]["phase"] != "remediate":
                phases.append({"phase": "remediate", "timestamp": event["timestamp"]})
        elif any(kw in msg_lower for kw in ["resolved", "recovered", "healthy", "report"]):
            if not phases or phases[-1]["phase"] != "resolved":
                phases.append({"phase": "resolved", "timestamp": event["timestamp"]})

    result = {
        "timeline": deduped,
        "total_events": len(deduped),
        "duration": duration,
        "key_events": key_events,
        "phase_transitions": phases,
    }

    return json.dumps(result, indent=2)
