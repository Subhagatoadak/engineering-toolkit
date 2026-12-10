from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from .core import read_json, write_json, sha, safe_path, snapshot, policy, run_check
from .analyze import scan


def plan_path(root):
    return root / ".engineering/plan.json"


def import_plan(root, filename):
    path = plan_path(root)
    if path.exists():
        raise ValueError("Plan already exists; edit or archive it explicitly.")
    text = safe_path(root, filename).read_text(encoding="utf-8")
    items = [m.group(1).strip() for line in text.splitlines() if (m := re.match(r"^\s*(?:[-*+] |\d+\. )(?:\[[ xX]\]\s*)?(.+)", line))]
    if not items:
        raise ValueError("No Markdown list requirements found; use atomic list items.")
    data = {"version": 1, "requirements": [{"id": f"REQ-{i:03}", "description": x, "source_paths": [], "acceptance": []} for i, x in enumerate(items, 1)]}
    write_json(path, data)
    return data


def validate_plan(root, data):
    reqs = data.get("requirements")
    if not isinstance(reqs, list) or not reqs:
        raise ValueError("Plan must have nonempty requirements")
    ids = set()
    for r in reqs:
        rid = r.get("id")
        if not isinstance(rid, str) or not rid or rid in ids or not str(r.get("description", "")).strip():
            raise ValueError("Requirement IDs must be unique and descriptions nonempty")
        ids.add(rid)
        paths = r.get("source_paths")
        tests = r.get("acceptance")
        if not isinstance(paths, list) or not paths or not isinstance(tests, list) or not tests:
            raise ValueError(rid + ": source paths and acceptance checks required")
        for name in paths:
            safe_path(root, name)
        for t in tests:
            if not isinstance(t.get("id"), str) or not t["id"] or not isinstance(t.get("argv"), list) or not t["argv"] or not all(isinstance(a, str) and a for a in t["argv"]):
                raise ValueError(rid + ": invalid acceptance check")
        if len({t["id"] for t in tests}) != len(tests):
            raise ValueError(rid + ": duplicate acceptance IDs")
    return reqs


def approve(root):
    path = plan_path(root)
    validate_plan(root, read_json(path))
    result = {"plan_sha256": sha(path.read_bytes())}
    write_json(root / ".engineering/approval.json", result)
    return result


def verify(root, execute=False):
    p = policy(root)
    before = snapshot(root)
    path = plan_path(root)
    results, errors = [], []
    if path.exists():
        reqs = validate_plan(root, read_json(path))
        a = root / ".engineering/approval.json"
        approved = a.exists() and read_json(a).get("plan_sha256") == sha(path.read_bytes())
        if not approved:
            errors.append("Plan not approved or changed since approval")
        for r in reqs:
            missing = [name for name in r["source_paths"] if not safe_path(root, name).is_file()]
            checks = [dict(id=t["id"], **run_check(root, t["argv"], p["timeout_seconds"], execute and approved and not missing)) for t in r["acceptance"]]
            status = "MISSING" if missing else "UNVERIFIED"
            if approved and not missing:
                if any(c["status"] == "FAIL" for c in checks):
                    status = "FAILED"
                elif all(c["status"] == "PASS" for c in checks):
                    status = "VERIFIED"
            results.append({"id": r["id"], "description": r["description"], "status": status, "missing": missing, "checks": checks})
    elif p["require_plan"]:
        errors.append("No implementation plan")
    checks = [dict(id=c["id"], **run_check(root, c["argv"], p["timeout_seconds"], execute)) for c in p["checks"]]
    analysis = scan(root)
    from .advanced import architecture
    analysis["findings"].extend(architecture(root, analysis)["findings"])
    after = snapshot(root)
    if before != after:
        errors.append("Repository changed while checks ran; evidence invalid")
        for r in results:
            if r["status"] == "VERIFIED":
                r["status"] = "UNVERIFIED"
    verified = sum(r["status"] == "VERIFIED" for r in results)
    passed = not errors and not analysis["findings"] and all(r["status"] == "VERIFIED" for r in results) and all(c["status"] == "PASS" for c in checks)
    report = {"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(), "snapshot": after,
              "gate": "PASS" if passed else "FAIL", "errors": errors, "requirements": results,
              "verified": verified, "total": len(results), "checks": checks, "analysis": analysis}
    state = root / ".engkit"
    write_json(state / "latest.json", report)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    write_json(state / "history" / (stamp + ".json"), report)
    return report


def report(root):
    r = read_json(root / ".engkit/latest.json")
    r["fresh"] = r["snapshot"] == snapshot(root)
    return r


def history(root):
    rows = []
    for path in sorted((root / ".engkit/history").glob("*.json")):
        r = read_json(path)
        rows.append({"timestamp": r["timestamp"], "verified": r["verified"], "total": r["total"], "findings": len(r["analysis"]["findings"]), "gate": r["gate"], "snapshot": r["snapshot"]})
    if len(rows) > 1:
        a, b = rows[-2:]
        b["delta_verified"] = b["verified"] - a["verified"]
        b["delta_findings"] = b["findings"] - a["findings"]
    return rows
