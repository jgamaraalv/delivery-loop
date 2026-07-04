#!/usr/bin/env bash
# Static-gate secret scanner (Layer 1 — §10/§11). Fails the gate on a committed secret VALUE.
#
# Scans TRACKED files (git ls-files) for real-key shapes — context7 keys (ctx7sk-…), OpenAI /
# Anthropic keys (sk-…/sk-ant-…), and PEM private-key headers. It deliberately does NOT grep
# the bare env-var NAME `OPENAI_API_KEY`: that string appears legitimately throughout the
# sidecar (os.environ reads), CLAUDE.md, and this design doc, so matching it would be all
# false positives. We flag the secret's VALUE, never its variable name.
#
# Allowlist: `.secretscanallow` lists exact, accepted tokens (one per line, `#` comments
# ignored) — e.g. the deliberately secret-SHAPED strings the detector's own unit fixtures
# carry, and any known-leaked key that is pending out-of-band rotation. A matched token on
# the allowlist is reported as a loud WARNING but does NOT fail the gate; ANY other match
# fails (exit 1). Rotating a leaked key changes its token, so a stale allowlist entry simply
# stops matching — it cannot silently keep a NEW secret green.
#
# Usage: ./scripts/secret_scan.sh        (run from anywhere inside the repo)
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

ALLOW_FILE=".secretscanallow"
exec python3 - "$ALLOW_FILE" <<'PY'
import re, subprocess, sys
from pathlib import Path

allow_file = sys.argv[1]
PATTERNS = [
    re.compile(r"ctx7sk-[0-9a-fA-F-]{8,}"),       # context7 key
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),       # OpenAI / Anthropic key
    re.compile(r"\bsk_(?:live|test)_[A-Za-z0-9]{16,}"),  # Stripe secret key
    re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"), # AWS access-key id
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{16,}"),  # GitHub token
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{8,}"), # Slack token
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),     # Google API key
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),  # PEM private-key header
]

allow_tokens, allow_paths = set(), []
p = Path(allow_file)
if p.is_file():
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("path:"):
            allow_paths.append(line[len("path:"):].strip())  # exact tracked path of a fixture
        else:
            allow_tokens.add(line)

def is_allowed(rel, token):
    return token in allow_tokens or rel in allow_paths

tracked = subprocess.run(["git", "ls-files", "-z"], capture_output=True, text=True, check=True)
files = [f for f in tracked.stdout.split("\0") if f and f != allow_file]

violations, warnings = [], []
for rel in files:
    try:
        text = Path(rel).read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        continue  # binary / unreadable — skip
    for n, line in enumerate(text.splitlines(), 1):
        for pat in PATTERNS:
            for m in pat.findall(line):
                token = m if isinstance(m, str) else m[0]
                rec = (rel, n, token)
                (warnings if is_allowed(rel, token) else violations).append(rec)

for rel, n, token in warnings:
    print(f"WARN  (allowlisted) {rel}:{n}: {token[:12]}… — pending rotation / test fixture")
for rel, n, token in violations:
    print(f"FAIL  secret value  {rel}:{n}: {token[:12]}…")

if violations:
    print(f"\n{len(violations)} unallowlisted secret value(s) in tracked files — failing the gate.",
          file=sys.stderr)
    sys.exit(1)
print(f"secret-scan clean: {len(files)} tracked file(s), "
      f"{len(warnings)} allowlisted exception(s), 0 new secrets.")
PY
