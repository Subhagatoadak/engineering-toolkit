from __future__ import annotations

from .analyze import scan
from .analysis_view import AnalysisSession
from .verify import report, history
from .core import policy


def serve(root):
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP("engineering-toolkit")
    session = AnalysisSession(root, scan)

    @mcp.tool()
    def analyze_complexity() -> dict:
        """Scan all eligible Python source, return summary and scan ID. No source-line cap."""
        return session.refresh()

    @mcp.tool()
    def get_analysis_page(scan_id: str, section: str = "findings", offset: int = 0, page_size: int = 25, path_prefix: str = "", rule: str = "") -> dict:
        """Read all captured analysis records in pages; continue until next_offset is null."""
        return session.get_page(scan_id, section, offset, page_size, path_prefix, rule)

    @mcp.tool()
    def analyze_dependencies(section: str = "dependency_edges", offset: int = 0, page_size: int = 25, path_prefix: str = "", refresh: bool = False) -> dict:
        """Read dependency edges, imports or cycles in pages; refresh after edits."""
        if section not in ("dependency_edges", "imports", "cycles"):
            raise ValueError("Choose dependency_edges, imports or cycles")
        return session.current_page(section, offset, page_size, path_prefix, refresh)

    @mcp.tool()
    def detect_placeholders(offset: int = 0, page_size: int = 25, path_prefix: str = "", refresh: bool = False) -> dict:
        """Read heuristic placeholder findings in pages; refresh after edits."""
        return session.current_page("findings", offset, page_size, path_prefix, refresh, "placeholder_candidate")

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
    def estimate_time_complexity(offset: int = 0, page_size: int = 25, path_prefix: str = "", refresh: bool = False) -> dict:
        """Read syntactic time estimates in pages; not proven bounds."""
        return session.current_page("time_complexity", offset, page_size, path_prefix, refresh)

    @mcp.tool()
    def estimate_space_complexity(offset: int = 0, page_size: int = 25, path_prefix: str = "", refresh: bool = False) -> dict:
        """Read space estimates in pages; unknown unless established."""
        return session.current_page("space_complexity", offset, page_size, path_prefix, refresh)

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
