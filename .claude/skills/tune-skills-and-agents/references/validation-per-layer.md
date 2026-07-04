# Validation per layer

Validation strategy depends on the layer of the change.

## Authored content (skills and agents)

For **skills** (`.SKILL.md`) and **agent personas** (`.md` under `.claude/agents/frontend/`), there is no behavioural test suite. Instead:

1. Re-read the entire file **end-to-end** for internal consistency
2. Check that every **cross-reference** still resolves:
   - Sibling skills (relative paths)
   - Agent names (exact match with `plugin.json`)
   - Relative paths to shared references

The **Layer-1 static tests** under `scripts/tests/` enforce these offline (they run in CI and are not your responsibility, but they catch drift):
- `test_skill_frontmatter.py` — SKILL.md structure and metadata
- `test_cross_references.py` — link resolution
- `test_hooks_coverage.py` — agent name parity between `plugin.json` and `hooks.json`
- `test_agent_memory_contract.py` — memory contract shape

## Python sidecar (`scripts/*.py`)

Validation **is** the `unittest` suite (see CLAUDE.md Commands section):

- Keep the suite green: `(cd scripts/tests && python3 -m unittest discover)` — ~503 tests
- For any behaviour change to the sidecar, add or adjust a test under `scripts/tests/`

## Contract changes (critical drift vectors)

When changing a **contract** (an agent name, the memory status-block shape, a matcher in `hooks.json`), the change affects multiple documents. Drift between them is the main failure mode.

**Grep for every mention** of the changed term across:
- All skills
- All agent personas
- All test files
- This guidance file

**Adding or removing a frontend agent requires updating both:**
- `plugin.json` (agent path list)
- `hooks.json` matchers (parity enforced by `test_hooks_coverage.py`)

## Cross-reference paths

Use **relative paths** for cross-references between skills and agents — that is the rule. The one exception is the agent-memory hook command in `hooks/hooks.json`, which uses `${CLAUDE_PLUGIN_ROOT}` because hooks run from the host repo's cwd and cannot use a skill-relative path.
