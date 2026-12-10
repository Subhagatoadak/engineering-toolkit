from __future__ import annotations

import argparse
import json
import sys
from .core import root_for, write_json, DEFAULT_POLICY, policy, safe_path
from .analysis_view import summary
from .analyze import scan
from .verify import import_plan, approve, verify, report, history


def main():
    p = argparse.ArgumentParser(prog="engkit")
    p.add_argument("--root", default=".")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("init", "baseline", "history", "report", "architecture", "remediate", "temporal"):
        sub.add_parser(name)
    analysis = sub.add_parser("analyze")
    analysis.add_argument("--summary", action="store_true")
    analysis.add_argument("--output", action="store_true", help="Save full JSON to .engkit/analysis.json; print summary")
    sub.add_parser("impact").add_argument("paths", nargs="+")
    for name in ("verify", "gate"):
        s = sub.add_parser(name)
        s.add_argument("--execute", action="store_true")
    plan = sub.add_parser("plan").add_subparsers(dest="action", required=True)
    plan.add_parser("import").add_argument("file")
    plan.add_parser("approve")
    install = sub.add_parser("install")
    install.add_argument("--agent", choices=["claude", "codex", "both"], default="both")
    hook = sub.add_parser("hook")
    hook.add_argument("--event", choices=["stop"], required=True)
    mcp = sub.add_parser("mcp")
    mcp.add_argument("--root", dest="mcp_root")
    a = p.parse_args()
    root = root_for(a.root)
    try:
        if a.cmd == "init":
            path = root / ".engineering/policy.json"
            if not path.exists():
                write_json(path, DEFAULT_POLICY)
            ignore = root / ".gitignore"
            old = ignore.read_text() if ignore.exists() else ""
            if ".engkit/" not in old.splitlines():
                ignore.write_text(old.rstrip() + "\n.engkit/\n")
            result = {"root": str(root), "policy": str(path)}
        elif a.cmd == "analyze":
            full = scan(root)
            result = summary(full) if a.summary or a.output else full
            if a.output:
                destination = safe_path(root, ".engkit/analysis.json")
                write_json(destination, full)
                result["full_report_path"] = str(destination)
        elif a.cmd == "baseline":
            result = {"finding_ids": [f["id"] for f in scan(root)["findings"]]}
            write_json(root / ".engineering/baseline.json", result)
        elif a.cmd == "plan":
            result = import_plan(root, a.file) if a.action == "import" else approve(root)
        elif a.cmd in ("verify", "gate"):
            result = verify(root, a.execute)
        elif a.cmd == "report":
            result = report(root)
        elif a.cmd == "history":
            result = history(root)
        elif a.cmd in ("architecture", "remediate", "temporal", "impact"):
            from .advanced import architecture, remediation, temporal_coupling, change_impact
            if a.cmd == "architecture":
                result = architecture(root)
            elif a.cmd == "remediate":
                result = remediation(root)
            elif a.cmd == "temporal":
                result = temporal_coupling(root)
            else:
                result = change_impact(root, a.paths)
        elif a.cmd == "install":
            from .install import install_agents
            result = install_agents(root, a.agent)
        elif a.cmd == "hook":
            from .hooks import stop
            return stop(root)
        elif a.cmd == "mcp":
            from .server import serve
            return serve(root_for(a.mcp_root or root))
        print(json.dumps(result, indent=2))
        return 1 if a.cmd == "gate" and result["gate"] != "PASS" else 0
    except (ValueError, OSError, KeyError, TypeError, ImportError) as exc:
        print("engkit: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
