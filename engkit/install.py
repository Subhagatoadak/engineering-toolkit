from __future__ import annotations

import importlib.resources as resources
import shlex
import shutil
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


def install_agents(root, agent):
    exe = shutil.which("engkit")
    command = shlex.join([exe, "--root", str(root), "hook", "--event", "stop"]) if exe else shlex.join([sys.executable, "-m", "engkit.cli", "--root", str(root), "hook", "--event", "stop"])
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
        if entry not in stops:
            stops.append(entry)
        write_json(path, settings)
        installed.append(hook_file)
    return {"installed_hooks": installed, "command": command, "note": "Review configuration, enable hook_enabled in policy, restart and trust hooks. MCP registration is manual."}
