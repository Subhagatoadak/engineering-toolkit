from __future__ import annotations

import collections
import fnmatch
import itertools
import subprocess
from pathlib import Path
from .core import policy, sha
from .analyze import scan


def architecture(root: Path, analysis=None):
    """Enforce configured module path rules over the available static import graph."""
    analysis = analysis if analysis is not None else scan(root)
    rules = policy(root).get("architecture_rules", [])
    findings = []
    for rule in rules:
        if not all(isinstance(rule.get(k), str) and rule[k] for k in ("id", "from", "deny")):
            raise ValueError("Architecture rule requires id, from and deny glob strings")
        for src, deps in analysis["dependency_edges"].items():
            for dst in deps:
                if fnmatch.fnmatchcase(src, rule["from"]) and fnmatch.fnmatchcase(dst, rule["deny"]):
                    findings.append({"id": sha((rule["id"] + src + dst).encode())[:16], "rule": "architecture_boundary", "path": src, "symbol": dst, "line": 0, "message": rule["id"] + ": forbidden import"})
    return {"findings": findings, "rules": len(rules), "limitations": analysis["limitations"]}


def change_impact(root: Path, paths: list[str]):
    """Reverse dependency reachability, not a prediction of all runtime effects."""
    graph = scan(root)["dependency_edges"]
    reverse = collections.defaultdict(set)
    for source, targets in graph.items():
        for target in targets:
            reverse[target].add(source)
    seen = set(paths)
    queue = collections.deque(paths)
    while queue:
        for dependent in reverse[queue.popleft()]:
            if dependent not in seen:
                seen.add(dependent)
                queue.append(dependent)
    return {"changed": paths, "potentially_affected": sorted(seen - set(paths)), "unmapped_inputs": sorted(set(paths) - set(graph)), "limitations": ["Static imports only; runtime effects, data contracts and external consumers are not covered"]}


def temporal_coupling(root: Path, limit=100, minimum=2):
    """Co-change counts and Jaccard similarity over recent non-merge commits."""
    if not 1 <= limit <= 1000 or minimum < 1:
        raise ValueError("limit must be 1..1000; minimum positive")
    try:
        commits = subprocess.check_output(["git", "-C", str(root), "rev-list", "--no-merges", "-n", str(limit), "HEAD"], timeout=15, text=True).splitlines()
        counts, pairs = collections.Counter(), collections.Counter()
        skipped = 0
        for commit in commits:
            raw = subprocess.check_output(["git", "-C", str(root), "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", "-z", commit], timeout=10)
            names = sorted(set(raw.decode("utf-8", errors="replace").split("\0")) - {""})
            if len(names) > 200:
                skipped += 1
                continue
            counts.update(names)
            pairs.update(itertools.combinations(names, 2))
        rows = [{"files": [a, b], "co_changes": n, "jaccard": round(n / (counts[a] + counts[b] - n), 3)} for (a, b), n in pairs.items() if n >= minimum]
        return {"status": "MEASURED", "commits_examined": len(commits) - skipped, "large_commits_skipped": skipped, "pairs": sorted(rows, key=lambda x: (-x["co_changes"], -x["jaccard"]))[:200], "limitations": ["Historical correlation, not causation; merges and commits touching >200 files excluded"]}
    except (OSError, subprocess.SubprocessError) as exc:
        return {"status": "UNVERIFIED", "reason": type(exc).__name__}


def remediation(root):
    """Generate structured tasks from actual current report, not model claims."""
    from .verify import report
    r = report(root)
    if not r["fresh"]:
        return {"status": "STALE", "tasks": [], "next": "Run fresh verification"}
    tasks = [{"kind": "requirement", "id": x["id"], "status": x["status"], "action": "Inspect missing sources and failed/unverified acceptance checks"} for x in r["requirements"] if x["status"] != "VERIFIED"]
    tasks += [{"kind": "finding", "id": x["id"], "path": x["path"], "line": x["line"], "action": x["message"]} for x in r["analysis"]["findings"]]
    tasks += [{"kind": "quality_check", "id": x["id"], "action": "Inspect configured check output", "status": x["status"]} for x in r["checks"] if x["status"] != "PASS"]
    tasks += [{"kind": "contract", "action": x} for x in r["errors"]]
    return {"status": r["gate"], "tasks": tasks}
