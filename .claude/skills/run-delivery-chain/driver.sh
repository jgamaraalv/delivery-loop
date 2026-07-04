#!/usr/bin/env bash
# driver.sh — drive the delivery-chain plugin's ONLY runtime: the agent-memory
# hook sidecar (scripts/agent_memory_hook.py), the exact way hooks/hooks.json
# invokes it.
#
# This plugin has no GUI/server/CLI. The deliverable is prose (skills + agent
# personas); the one executable component is the Python hook sidecar that injects
# per-role memory at SubagentStart and persists an episode at SubagentStop.
#
# This driver proves the full PERSIST -> INJECT round-trip across the real OS
# process boundary, using the live-harness event shape (transcript_path + a JSONL
# transcript whose assistant message nests text under message.content[], carrying
# a fenced ```status block). It is the harness an agent uses to confirm "the
# runtime works on this machine" without spinning up a real `claude` session.
#
# Usage:
#   .claude/skills/run-delivery-chain/driver.sh
#
# Exit 0 = every assertion held. Non-zero = a step failed (message says which).
# No args, no network, no API key, stdlib python3 only.
set -euo pipefail

# Resolve the plugin root from THIS script's location (skill is 3 dirs deep:
# <root>/.claude/skills/run-delivery-chain/driver.sh), so the driver works from
# any cwd — mirroring how the real hook resolves via ${CLAUDE_PLUGIN_ROOT}.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
HOOK="$PLUGIN_ROOT/scripts/agent_memory_hook.py"

AGENT="frontend-engineer"   # one of the personas the hooks.json matcher covers
PY="${PYTHON:-python3}"

[ -f "$HOOK" ] || { echo "FAIL: sidecar not found at $HOOK"; exit 1; }

# Isolated host repo so the round-trip never touches the real plugin tree.
# CLAUDE_PROJECT_DIR is the host root the sidecar reads + writes the store under.
HOST="$(mktemp -d)"
# Strip any ambient key so Phases 2-3 (OpenAI lesson/embeddings) stay keyless,
# exercising the deterministic phases (persist, curation, patterns) only.
unset OPENAI_API_KEY || true
export CLAUDE_PROJECT_DIR="$HOST"
export CLAUDE_PLUGIN_ROOT="$PLUGIN_ROOT"
trap 'rm -rf "$HOST"' EXIT

STORE="$HOST/.claude/agent-memory/$AGENT/episodic"
fail() { echo "FAIL: $1"; exit 1; }
run_hook() { "$PY" "$HOOK" "$1"; }   # reads event JSON on stdin, writes JSON on stdout

echo "=== delivery-chain runtime driver ==="
echo "plugin root : $PLUGIN_ROOT"
echo "host repo   : $HOST"
echo "agent       : $AGENT"
echo "shipped cmd : python3 \$CLAUDE_PLUGIN_ROOT/scripts/agent_memory_hook.py <subcommand>"
echo

# --- 1. SubagentStop: persist an episode from a live-harness transcript --------
# Build a JSONL transcript exactly like the live harness: an assistant turn whose
# content is a list of typed blocks; the text block ends with a fenced status block.
TRANSCRIPT="$HOST/transcript.jsonl"
"$PY" - "$TRANSCRIPT" <<'PY'
import json, sys
status = (
    "```status\n"
    "taskId: T-501\n"
    "status: completed\n"
    "objective: wire the dashboard export button to the FE export hook\n"
    "filesTouched[]: src/features/export/useExport.ts\n"
    "gatesRun[]: e2e, code-review\n"
    "notes: gate green on first run; export hook covered by cypress spec\n"
    "```"
)
entry = {
    "type": "assistant",
    "message": {
        "role": "assistant",
        "content": [
            {"type": "text", "text": "Implemented the export wiring.\n\n" + status},
        ],
    },
}
with open(sys.argv[1], "w", encoding="utf-8") as f:
    f.write(json.dumps({"type": "user", "message": {"role": "user", "content": "go"}}) + "\n")
    f.write(json.dumps(entry) + "\n")
PY

STOP_EVENT=$(printf '{"agent_type":"%s","transcript_path":"%s"}' "$AGENT" "$TRANSCRIPT")
echo "[1] SubagentStop  -> persist episode from transcript.jsonl"
echo "$STOP_EVENT" | run_hook subagent-stop >/dev/null

[ -d "$STORE" ] || fail "no episodic store created under $STORE"
COUNT=$(find "$STORE" -type f | wc -l | tr -d ' ')
[ "$COUNT" = "1" ] || fail "expected exactly 1 episode, found $COUNT"
EP=$(find "$STORE" -type f)
grep -q "T-501" "$EP" || fail "persisted episode missing taskId T-501"
echo "    OK  1 episode written: ${EP#$HOST/}"
echo

# --- 2. SubagentStart: inject that episode back, wrapped in the envelope -------
# The envelope only wraps the output when enrichment ADDS a block (the documented
# byte-identity contract in agent_memory_hook._enrich_context): keyless, ranked
# retrieval yields nothing, so a bare episode would inject WITHOUT the envelope.
# Seed one lesson (the reflection store loads keyless) so enrichment fires and we
# see the real production injection shape — envelope + labeled tiers.
LESSONS="$HOST/.claude/reflection_store/lessons"
mkdir -p "$LESSONS"
cat > "$LESSONS/20260101T000000_000000Z_T-501_000.json" <<'JSON'
{"situation":"A gate failed mid-task.","action":"Re-grounded against the live code before retrying.","result":"The retry passed.","lesson":"Verify injected memory against live code before trusting it."}
JSON

START_EVENT=$(printf '{"agent_type":"%s"}' "$AGENT")
echo "[2] SubagentStart -> inject per-role memory (episode + seeded lesson)"
CTX=$(echo "$START_EVENT" | run_hook subagent-start \
  | "$PY" -c 'import json,sys;print(json.load(sys.stdin)["hookSpecificOutput"]["additionalContext"])')

HDR=$(printf '%s' "$CTX" | grep -c "=== AGENT MEMORY" || true)
[ "$HDR" = "1" ] || fail "AGENT MEMORY envelope must wrap output exactly once (found $HDR)"
printf '%s' "$CTX" | grep -q "\[prior_experience\]" || fail "episode must inject under [prior_experience]"
printf '%s' "$CTX" | grep -q "T-501" || fail "injected memory missing the persisted episode (T-501)"
printf '%s' "$CTX" | grep -q "\[relevant_lessons\]" || fail "seeded lesson must inject under [relevant_lessons]"
echo "    OK  envelope wraps once; episode under [prior_experience], lesson under [relevant_lessons]"
echo "    --- injected additionalContext (verbatim) ---"
printf '%s\n' "$CTX" | sed 's/^/    | /'
echo

# --- 3. Negative: a prose-only turn persists ZERO episodes ---------------------
echo "[3] SubagentStop  -> prose-only turn (no status block) persists nothing"
PROSE_EVENT=$(printf '{"agent_type":"%s","last_assistant_message":"Reviewed the diff; LGTM, no blocking issues."}' "$AGENT")
echo "$PROSE_EVENT" | run_hook subagent-stop >/dev/null
COUNT2=$(find "$STORE" -type f | wc -l | tr -d ' ')
[ "$COUNT2" = "1" ] || fail "prose-only turn must NOT add an episode (count went $COUNT -> $COUNT2)"
echo "    OK  episode count unchanged (still 1) — prose carries no (taskId,status)"
echo

# --- 4. Robustness: malformed stdin must still exit 0 (never block a Stop) -----
echo "[4] SubagentStop  -> malformed stdin still exits 0"
set +e
echo "not valid json!!!" | run_hook subagent-stop >/dev/null 2>&1
RC=$?
set -e
[ "$RC" = "0" ] || fail "malformed stdin must exit 0 (got $RC) — exit 2 would block the Stop hook"
echo "    OK  exit 0 on garbage input"
echo

echo "=== ALL CHECKS PASSED — the agent-memory runtime round-trips end to end ==="
