import json
import os


def _load_runbooks() -> list[dict]:
    """Load runbooks from the embedded JSON knowledge base."""
    data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
    runbooks_path = os.path.join(data_dir, "runbooks.json")
    with open(runbooks_path) as f:
        return json.load(f)


def lookup_runbook(
    symptoms: list[str],
    resource_type: str = "",
    namespace: str = "",
) -> str:
    """Match observed symptoms to known runbooks and remediation solutions.

    Given a list of symptoms observed during incident investigation, returns
    the most relevant runbooks with step-by-step remediation guidance. Matches
    against an embedded knowledge base of common Kubernetes failure modes.

    Call this during the DIAGNOSE phase after gathering initial evidence from
    pod logs, events, and metrics.

    Parameters:
    - symptoms: List of observed symptoms, e.g. ['CrashLoopBackOff', 'ImagePullBackOff']
    - resource_type: Optional K8s resource type for context (e.g., 'Deployment', 'StatefulSet')
    - namespace: Optional namespace for context
    """
    runbooks = _load_runbooks()
    symptoms_lower = [s.lower() for s in symptoms]

    matches = []
    for runbook in runbooks:
        runbook_symptoms = [s.lower() for s in runbook.get("symptoms", [])]
        matched_symptoms = [s for s in symptoms_lower if any(rs in s or s in rs for rs in runbook_symptoms)]

        if not matched_symptoms:
            continue

        # Calculate confidence based on symptom overlap
        confidence = len(matched_symptoms) / max(len(symptoms_lower), 1)

        # Boost confidence if resource type matches
        if resource_type and resource_type.lower() in [
            rt.lower() for rt in runbook.get("resource_types", [])
        ]:
            confidence = min(confidence + 0.15, 1.0)

        matches.append(
            {
                "runbook_id": runbook["id"],
                "title": runbook["title"],
                "confidence": round(confidence, 2),
                "symptoms_matched": matched_symptoms,
                "category": runbook.get("category", "general"),
                "remediation_steps": runbook.get("remediation_steps", []),
                "escalation_criteria": runbook.get("escalation_criteria", ""),
                "related_metrics": runbook.get("related_metrics", []),
            }
        )

    # Sort by confidence descending
    matches.sort(key=lambda m: m["confidence"], reverse=True)

    result = {
        "query": {
            "symptoms": symptoms,
            "resource_type": resource_type,
            "namespace": namespace,
        },
        "matches_found": len(matches),
        "runbooks": matches[:5],  # Return top 5 matches
    }

    return json.dumps(result, indent=2)
