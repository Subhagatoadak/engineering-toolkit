from __future__ import annotations

from .analyze import scan
from .verify import report, history
from .core import policy


def serve(root):
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP("engineering-toolkit")

    @mcp.tool()
    def analyze_complexity() -> dict:
        """Scan Python functions and return measured approximate complexity and findings."""
        return scan(root)

    @mcp.tool()
    def analyze_dependencies() -> dict:
        """Return approximate absolute-import graph and cycle candidates."""
        r = scan(root)
        return {k: r[k] for k in ("imports", "dependency_edges", "cycles", "limitations")}

    @mcp.tool()
    def detect_placeholders() -> list[dict]:
        """Return heuristic empty implementation findings."""
        return [f for f in scan(root)["findings"] if f["rule"] == "placeholder_candidate"]

    @mcp.tool()
    def get_plan_progress() -> dict:
        """Read last evidence report and check its freshness. Does not execute tests."""
        r = report(root)
        return {k: r[k] for k in ("verified", "total", "requirements", "fresh", "errors")}

    @mcp.tool()
    def get_quality_gate() -> dict:
        """Read gate evidence; stale reports cannot establish current passing status."""
        r = report(root)
        return {"gate": r["gate"] if r["fresh"] else "UNVERIFIED", "fresh": r["fresh"], "checks": r["checks"], "errors": r["errors"]}

    @mcp.tool()
    def compare_iterations() -> list[dict]:
        """Read historical verified progress and finding counts."""
        return history(root)

    @mcp.tool()
    def get_engineering_policy() -> dict:
        """Read repository engineering policy."""
        return policy(root)

    @mcp.tool()
    def estimate_time_complexity() -> list[dict]:
        """Return syntactic time complexity candidates, not proven bounds."""
        return scan(root)["functions"]

    @mcp.tool()
    def estimate_space_complexity() -> list[dict]:
        """Return unknown space estimates unless manually established; no false precision."""
        return [{"path": f["path"], "symbol": f["symbol"], "space_candidate": f["space_candidate"]} for f in scan(root)["functions"]]

    @mcp.tool()
    def compare_architecture() -> dict:
        """Check configured denied import boundaries."""
        from .advanced import architecture
        return architecture(root)

    @mcp.tool()
    def get_change_impact(paths: list[str]) -> dict:
        """Estimate reverse dependency impact of changed repository paths."""
        from .advanced import change_impact
        return change_impact(root, paths)

    @mcp.tool()
    def analyze_temporal_coupling() -> dict:
        """Measure recent Git file co-change relationships."""
        from .advanced import temporal_coupling
        return temporal_coupling(root)

    @mcp.tool()
    def generate_remediation_plan() -> dict:
        """Generate remediation tasks from a fresh independent report."""
        from .advanced import remediation
        return remediation(root)

    mcp.run(transport="stdio")
