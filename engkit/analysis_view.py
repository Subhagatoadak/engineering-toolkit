"""Paginate reporting without imposing a source-line limit."""
from collections import Counter
from datetime import datetime, timezone
from uuid import uuid4

SECTIONS = ("functions", "findings", "imports", "dependency_edges", "cycles", "time_complexity", "space_complexity")


def summary(result):
    return {"language": result["language"], "files_scanned": result["files_scanned"],
            "files_analyzed": result["files_analyzed"], "files_incomplete_count": len(result["files_incomplete"]),
            "functions_total": len(result["functions"]), "findings_total": len(result["findings"]),
            "findings_by_rule": dict(Counter(f["rule"] for f in result["findings"])),
            "cycles_total": len(result["cycles"]), "source_line_limit": None,
            "limitations": result["limitations"]}


def page(result, section, offset=0, page_size=25, path_prefix="", rule=""):
    if section not in SECTIONS:
        raise ValueError("Unknown section: " + section)
    if type(offset) is not int or offset < 0 or type(page_size) is not int or not 1 <= page_size <= 100:
        raise ValueError("offset must be nonnegative; page_size must be 1..100 (response only)")
    if rule and section != "findings":
        raise ValueError("rule filter applies only to findings")
    if section in ("imports", "dependency_edges"):
        rows = [{"path": p, "target": t} for p, targets in result[section].items() for t in targets]
    elif section in ("time_complexity", "space_complexity"):
        keys = ("path", "symbol", "line", "time_candidate", "assumptions") if section == "time_complexity" else ("path", "symbol", "line", "space_candidate")
        rows = [{k: f[k] for k in keys} for f in result["functions"]]
    else:
        rows = result[section]
    if path_prefix:
        rows = [r for r in rows if (any(p.startswith(path_prefix) for p in r) if section == "cycles" else r.get("path", "").startswith(path_prefix))]
    if rule:
        rows = [r for r in rows if r.get("rule") == rule]
    end = min(offset + page_size, len(rows))
    return {"section": section, "total_records": len(rows), "offset": offset, "returned": len(rows[offset:end]),
            "next_offset": end if end < len(rows) else None, "records": rows[offset:end]}


class AnalysisSession:
    def __init__(self, root, scanner):
        self.root, self.scanner = root, scanner
        self.result = None
        self.scan_id = None
        self.scanned_at = None

    def refresh(self):
        self.result = self.scanner(self.root)
        self.scan_id = uuid4().hex
        self.scanned_at = datetime.now(timezone.utc).isoformat()
        return {"scan_id": self.scan_id, "scanned_at": self.scanned_at, "summary": summary(self.result),
                "sections": list(SECTIONS), "note": "All eligible Python files attempted. Read all pages until next_offset is null; refresh after edits."}

    def get_page(self, scan_id, section, offset=0, page_size=25, path_prefix="", rule=""):
        if self.result is None or self.scan_id != scan_id:
            raise ValueError("Unknown or replaced scan ID; run analyze_complexity again")
        return {"scan_id": self.scan_id, "scanned_at": self.scanned_at, **page(self.result, section, offset, page_size, path_prefix, rule)}

    def current_page(self, section, offset=0, page_size=25, path_prefix="", refresh=False, rule=""):
        if self.result is None or refresh:
            self.refresh()
        return self.get_page(self.scan_id, section, offset, page_size, path_prefix, rule)
