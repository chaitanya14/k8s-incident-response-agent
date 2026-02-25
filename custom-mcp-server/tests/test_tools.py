import json
import sys
import os

# Add the parent directory to path so we can import src
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.tools.severity_classifier import classify_severity
from src.tools.timeline import get_incident_timeline
from src.tools.incident_report import create_incident_report
from src.tools.runbook_lookup import lookup_runbook


class TestClassifySeverity:
    def test_p1_data_loss(self):
        result = json.loads(classify_severity(
            affected_pods=1, total_pods=10,
            is_customer_facing=False, has_data_loss=True,
        ))
        assert result["severity"] == "P1"
        assert result["escalation_required"] is True

    def test_p1_high_impact_customer_facing(self):
        result = json.loads(classify_severity(
            affected_pods=6, total_pods=10,
            is_customer_facing=True,
        ))
        assert result["severity"] == "P1"

    def test_p1_high_error_rate(self):
        result = json.loads(classify_severity(
            affected_pods=1, total_pods=10,
            is_customer_facing=False, error_rate_percent=55,
        ))
        assert result["severity"] == "P1"

    def test_p2_moderate_customer_impact(self):
        result = json.loads(classify_severity(
            affected_pods=3, total_pods=10,
            is_customer_facing=True,
        ))
        assert result["severity"] == "P2"

    def test_p3_limited_impact(self):
        result = json.loads(classify_severity(
            affected_pods=2, total_pods=10,
            is_customer_facing=False,
        ))
        assert result["severity"] == "P3"

    def test_p4_single_non_customer_pod(self):
        result = json.loads(classify_severity(
            affected_pods=1, total_pods=100,
            is_customer_facing=False,
        ))
        assert result["severity"] == "P4"

    def test_output_structure(self):
        result = json.loads(classify_severity(
            affected_pods=1, total_pods=10,
            is_customer_facing=True,
        ))
        assert "severity" in result
        assert "justification" in result
        assert "response_sla" in result
        assert "escalation_required" in result
        assert "notification_channels" in result


class TestGetIncidentTimeline:
    def test_sorts_events_chronologically(self):
        events = [
            {"timestamp": "2026-02-24T10:05:00Z", "source": "k8s", "message": "Second event"},
            {"timestamp": "2026-02-24T10:00:00Z", "source": "k8s", "message": "First event"},
            {"timestamp": "2026-02-24T10:10:00Z", "source": "k8s", "message": "Third event"},
        ]
        result = json.loads(get_incident_timeline(events))
        assert result["timeline"][0]["message"] == "First event"
        assert result["timeline"][2]["message"] == "Third event"
        assert result["total_events"] == 3

    def test_deduplicates_consecutive(self):
        events = [
            {"timestamp": "2026-02-24T10:00:00Z", "source": "k8s", "message": "Same event"},
            {"timestamp": "2026-02-24T10:01:00Z", "source": "k8s", "message": "Same event"},
            {"timestamp": "2026-02-24T10:02:00Z", "source": "k8s", "message": "Different event"},
        ]
        result = json.loads(get_incident_timeline(events))
        assert result["total_events"] == 2

    def test_identifies_key_events(self):
        events = [
            {"timestamp": "2026-02-24T10:00:00Z", "source": "k8s", "message": "Normal", "severity": "info"},
            {"timestamp": "2026-02-24T10:01:00Z", "source": "k8s", "message": "Bad thing", "severity": "error"},
            {"timestamp": "2026-02-24T10:02:00Z", "source": "k8s", "message": "Very bad", "severity": "critical"},
        ]
        result = json.loads(get_incident_timeline(events))
        assert len(result["key_events"]) == 2

    def test_empty_events(self):
        result = json.loads(get_incident_timeline([]))
        assert "error" in result

    def test_calculates_duration(self):
        events = [
            {"timestamp": "2026-02-24T10:00:00Z", "source": "k8s", "message": "Start"},
            {"timestamp": "2026-02-24T10:30:00Z", "source": "k8s", "message": "End"},
        ]
        result = json.loads(get_incident_timeline(events))
        assert "30 minutes" in result["duration"]

    def test_time_filter(self):
        events = [
            {"timestamp": "2026-02-24T09:00:00Z", "source": "k8s", "message": "Before"},
            {"timestamp": "2026-02-24T10:00:00Z", "source": "k8s", "message": "During"},
            {"timestamp": "2026-02-24T11:00:00Z", "source": "k8s", "message": "After"},
        ]
        result = json.loads(get_incident_timeline(
            events, start_time="2026-02-24T09:30:00Z", end_time="2026-02-24T10:30:00Z"
        ))
        assert result["total_events"] == 1
        assert result["timeline"][0]["message"] == "During"


class TestCreateIncidentReport:
    def test_generates_markdown(self):
        report = create_incident_report(
            incident_id="INC-2026-0001",
            title="CrashLoopBackOff in nginx-web",
            severity="P2",
            summary="The nginx-web deployment entered CrashLoopBackOff due to a bad image tag.",
            affected_resources=["deployment/nginx-web", "pod/nginx-web-abc123"],
            root_cause="Image tag nginx:DOES-NOT-EXIST-99 does not exist in the registry.",
            remediation_steps=[
                "Identified bad image tag via kubectl describe",
                "Rolled back deployment to previous revision",
                "Verified pods are healthy",
            ],
            timeline_events=[
                {"timestamp": "2026-02-24T10:00:00Z", "description": "Bad image deployed"},
                {"timestamp": "2026-02-24T10:05:00Z", "description": "Pods entered CrashLoopBackOff"},
                {"timestamp": "2026-02-24T10:15:00Z", "description": "Rollback completed"},
            ],
            status="resolved",
            oncall_engineer="SRE Bot",
        )
        assert "# Incident Report: INC-2026-0001" in report
        assert "CrashLoopBackOff in nginx-web" in report
        assert "P2" in report
        assert "deployment/nginx-web" in report
        assert "Rolled back deployment" in report
        assert "resolved" in report.lower()

    def test_default_status(self):
        report = create_incident_report(
            incident_id="INC-2026-0002",
            title="Test",
            severity="P4",
            summary="Test incident.",
            affected_resources=["pod/test"],
            root_cause="Testing.",
            remediation_steps=["Step 1"],
            timeline_events=[],
        )
        assert "Investigating" in report


class TestLookupRunbook:
    def test_matches_crashloop(self):
        result = json.loads(lookup_runbook(
            symptoms=["CrashLoopBackOff", "ImagePullBackOff"],
        ))
        assert result["matches_found"] > 0
        # Should match RB-001 with high confidence
        top_match = result["runbooks"][0]
        assert top_match["runbook_id"] == "RB-001"
        assert len(top_match["remediation_steps"]) > 0

    def test_matches_oomkilled(self):
        result = json.loads(lookup_runbook(
            symptoms=["OOMKilled", "exit code 137"],
        ))
        assert result["matches_found"] > 0
        ids = [r["runbook_id"] for r in result["runbooks"]]
        assert "RB-003" in ids

    def test_matches_failed_rollout(self):
        result = json.loads(lookup_runbook(
            symptoms=["Readiness probe failed", "rollout stalled"],
            resource_type="Deployment",
        ))
        assert result["matches_found"] > 0
        ids = [r["runbook_id"] for r in result["runbooks"]]
        assert "RB-005" in ids

    def test_resource_type_boost(self):
        # With resource_type should have higher confidence than without
        result_with = json.loads(lookup_runbook(
            symptoms=["CrashLoopBackOff"],
            resource_type="Deployment",
        ))
        result_without = json.loads(lookup_runbook(
            symptoms=["CrashLoopBackOff"],
        ))
        if result_with["runbooks"] and result_without["runbooks"]:
            assert result_with["runbooks"][0]["confidence"] >= result_without["runbooks"][0]["confidence"]

    def test_no_match(self):
        result = json.loads(lookup_runbook(
            symptoms=["completely_unknown_symptom_xyz"],
        ))
        assert result["matches_found"] == 0

    def test_output_structure(self):
        result = json.loads(lookup_runbook(
            symptoms=["OOMKilled"],
        ))
        assert "query" in result
        assert "matches_found" in result
        assert "runbooks" in result
        if result["runbooks"]:
            rb = result["runbooks"][0]
            assert "runbook_id" in rb
            assert "title" in rb
            assert "confidence" in rb
            assert "remediation_steps" in rb
