from __future__ import annotations

import json
import sys
from .core import policy
from .verify import verify


def stop(root):
    # Both agents supply JSON via stdin. Never read transcripts or prompt text.
    try:
        event = json.load(sys.stdin)
        p = policy(root)
        if not p["hook_enabled"]:
            print("{}")
            return 0
        r = verify(root, p["hook_execute"])
        if r["gate"] == "PASS":
            print("{}")
            return 0
        summary = f"Engineering gate failed: {r['verified']}/{r['total']} verified, {len(r['analysis']['findings'])} findings. Read .engkit/latest.json. Fix only authorized issues; do not weaken checks."
        if event.get("stop_hook_active"):
            print(json.dumps({"systemMessage": summary + " Automatic continuation limit reached; report unresolved blockers."}))
            return 0
        print(json.dumps({"decision": "block", "reason": summary}))
        return 0
    except Exception as exc:
        print(json.dumps({"systemMessage": "engkit verification error: " + type(exc).__name__ + "; do not claim verified delivery."}))
        return 0
