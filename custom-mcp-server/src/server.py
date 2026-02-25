from mcp.server.fastmcp import FastMCP

from src.tools.incident_report import create_incident_report
from src.tools.runbook_lookup import lookup_runbook
from src.tools.severity_classifier import classify_severity
from src.tools.timeline import get_incident_timeline

mcp = FastMCP("k8s-incident-mcp-server")

mcp.tool()(create_incident_report)
mcp.tool()(lookup_runbook)
mcp.tool()(classify_severity)
mcp.tool()(get_incident_timeline)


def main():
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
