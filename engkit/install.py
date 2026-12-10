from __future__ import annotations

import importlib.resources as resources
import shlex
import subprocess
from pathlib import Path
import sys
from .core import read_json, write_json

INSTRUCTIONS = """<!-- engkit:start -->
## Engineering assurance
Read .engineering/policy.json and the approved plan before modifying code.
Use engkit analyze before reporting code quality. Use engkit verify --execute only
for reviewed, trusted repository checks. A requirement is complete only if the
current evidence verifies its acceptance tests. Never edit the approval, tests or
policy to make a failing gate pass without explicit human authorization.
Report missing checks, failed tests, estimates and stale evidence separately.
Run engkit gate --execute before claiming verified delivery. Do not endlessly
retry; report blockers when progress stalls.
<!-- engkit:end -->
"""


def is_managed_hook(command, root):
    """Recognize only our exact legacy/new stop invocation for this root."""
    try:
        args = shlex.split(command)
    except (ValueError, TypeError):
        return False
    suffix = ["--root", str(root), "hook", "--event", "stop"]
    if args[-5:] != suffix:
        return False
    prefix = args[:-5]
    return ((len(prefix) == 1 and Path(prefix[0]).name == "engkit") or
            (len(prefix) in (3, 4) and Path(prefix[0]).name.startswith("python") and
             prefix[1:] in (["-m", "engkit.cli"], ["-I", "-m", "engkit.cli"])))


def install_agents(root, agent):
    # Use the current, verified interpreter, not a possibly stale PATH entry.
    # Isolated mode ignores user PYTHONPATH and cwd-based imports.
    prefix = [sys.executable, "-I", "-m", "engkit.cli"]
    probe = subprocess.run(prefix + ["--help"], cwd=root, capture_output=True, text=True, timeout=15)
    if probe.returncode != 0:
        raise ValueError("Cannot import engkit from the selected interpreter in isolated mode. Install a regular wheel in a dedicated local venv: " + probe.stderr.strip())
    command = shlex.join(prefix + ["--root", str(root), "hook", "--event", "stop"])
    installed = []
    targets = []
    if agent in ("claude", "both"):
        targets.append(("CLAUDE.md", ".claude/skills", ".claude/settings.json"))
    if agent in ("codex", "both"):
        targets.append(("AGENTS.md", ".agents/skills", ".codex/hooks.json"))
    for instructions, skills_dir, hook_file in targets:
        path = root / instructions
        old = path.read_text() if path.exists() else ""
        if "<!-- engkit:start -->" not in old:
            path.write_text(old.rstrip() + "\n\n" + INSTRUCTIONS)
        for skill in resources.files("engkit").joinpath("skills").iterdir():
            source = skill.joinpath("SKILL.md")
            if not source.is_file():
                continue
            dest = root / skills_dir / skill.name / "SKILL.md"
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                dest.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
            elif dest.read_text(encoding="utf-8") != source.read_text(encoding="utf-8"):
                raise ValueError("Existing skill differs: " + str(dest))
        path = root / hook_file
        settings = read_json(path) if path.exists() else {}
        stops = settings.setdefault("hooks", {}).setdefault("Stop", [])
        entry = {"hooks": [{"type": "command", "command": command, "timeout": 600}]}
        # Migrate the exact old toolkit hook; retain unrelated handlers.
        found = False
        for group in stops:
            if not isinstance(group, dict):
                continue
            handlers = group.get("hooks", [])
            kept = []
            for handler in handlers:
                if isinstance(handler, dict) and handler.get("type") == "command" and is_managed_hook(handler.get("command", ""), root):
                    if not found:
                        kept.append({**handler, "command": command})
                        found = True
                else:
                    kept.append(handler)
            group["hooks"] = kept
        stops[:] = [g for g in stops if not isinstance(g, dict) or g.get("hooks")]
        if not found:
            stops.append(entry)
        write_json(path, settings)
        installed.append(hook_file)
    return {"installed_hooks": installed, "command": command, "note": "Review configuration, enable hook_enabled in policy, restart and trust hooks. MCP registration is manual."}
