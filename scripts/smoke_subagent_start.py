#!/usr/bin/env python3
"""Phase-0 SubagentStart smoke hook.

Proves — before any agent-memory sidecar exists — that a plugin-level
SubagentStart hook fires against the live harness and that its
``additionalContext`` reaches the dispatched subagent's first turn.

Reads the SubagentStart event JSON on stdin (carries ``agent_type``, the
dispatched agent's ``name`` frontmatter) and emits a fixed marker as
``additionalContext`` per the hooks output contract. Stdlib only; never blocks.
"""

import json
import sys

MARKER_PREFIX = "AGENT_MEMORY_SMOKE_MARKER"


def build_marker(agent_type: str) -> str:
    """Return the fixed Phase-0 marker keyed by the live agent_type."""
    return f"{MARKER_PREFIX}:{agent_type}"


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        event = {}

    agent_type = event.get("agent_type", "unknown")
    marker = build_marker(agent_type)

    output = {
        "hookSpecificOutput": {
            "hookEventName": "SubagentStart",
            "additionalContext": (
                f"{marker} (Phase-0 smoke: this subagent's agent_type is "
                f"'{agent_type}'.)"
            ),
        }
    }
    json.dump(output, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
