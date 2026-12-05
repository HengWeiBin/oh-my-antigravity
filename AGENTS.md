# Oh-My-Antigravity — Agent Instructions

## What This Is

Google Antigravity plugin. Contains 11 agent profiles, 36 skills, and a hook-based lifecycle interceptor system (Python). All files are configuration/prompts/scripts — not a traditional application.

## Python Toolchain

- **Python 3.13** (`.python-version`). Use `uv run` for everything.
- **Test:** `uv run pytest scripts/tests/`
- **Lint:** `uv run ruff check scripts/`
- Dependencies live in `pyproject.toml`. Lockfile: `uv.lock`.

## Directory Layout

| Path | What |
|------|------|
| `agents/` | 11 agent profile `.md` files with YAML frontmatter. Orchestrators: sisyphus, atlas, prometheus, metis, momus. Workers: hephaestus, sisyphus-junior, explore, librarian, oracle, multimodal-looker. |
| `skills/` | 36 skill directories. Each has a `SKILL.md`. |
| `rules/` | `oh-my-openagent-rules.md` — native rules loaded into every session. |
| `scripts/` | Hook interceptors (Python). Entry points: `session_start.py`, `pre_invocation.py`, `pre_tool_use.py`, `post_tool_use.py`, `stop.py`. Shared logic in `scripts/hooks/`. |
| `hooks.json` | Hook router config — named hook group `"oh-my-antigravity"` with 5-phase lifecycle: `SessionStart`, `PreInvocation`, `PreToolUse`, `PostToolUse`, `Stop`. |
| `plugin.json` | Plugin metadata. |

## Hook System

Five hook phases, all Python scripts reading JSON from stdin and writing JSON to stdout:

- **SessionStart** (`session_start.py`) — Runs once per conversation session. Injects: codegraph recommendation when `.codegraph` and MCP are active.
- **PreInvocation** (`pre_invocation.py`) — Runs on every user turn. Injects: todo preservation/continuation, agent reminders, keyword detection, skill auto-loading for subagents. (`AGENTS.md` and `rules/` are loaded natively by Antigravity).
- **PreToolUse** (`pre_tool_use.py`) — Intercepts `write_file`, `edit_file`, and `run_command` (with legacy aliases `write_to_file`, `replace_file_content`, `multi_replace_file_content` still guarded in policy). Enforces role-based permissions: orchestrators can NOT write code (only `.md`, `.agents/`, `.omo/`), workers can NOT write plugin config or `.omo/` state.
- **PostToolUse** (`post_tool_use.py`) — Intercepts `invoke_subagent`, `write_file`, `edit_file`, and `read_file`. Injects 4-phase verification reminder, empty response detection, comment checker, plan format validator.
- **Stop** (`stop.py`) — Intercepts agent completion to enforce plan continuation when tasks remain incomplete.

Hook paths in `hooks.json` are grouped under the top-level `"oh-my-antigravity"` key and use portable `<plugin-root>`-relative paths by default (`uv run python ./scripts/...`), while `setup_hooks.py` can render explicit/custom absolute paths if needed. Do not hardcode user paths in new code.

## Agent Roles

- **Orchestrators** (no code edits): sisyphus, atlas, prometheus, metis, momus
- **Workers** (implement code): hephaestus, sisyphus-junior
- **Research**: explore, librarian, oracle, multimodal-looker

## Key Conventions

- Orchestrators must NOT edit source code. Use `invoke_subagent`.
- Workers must NOT edit `.agents/`, `rules/`, `hooks.json`, `plugin.json`, or `.omo/` plan/task state.
- After delegating to a subagent, verify all changes with tool calls — read files, run tests, run lsp. Do not trust subagent self-assessment.
- Skills use `uv run` for Python scripts. TypeScript/JS skills use `bun` or Node.
- `axios` is banned in TS/JS modules. Use `ky` or `undici`.

## Skill Auto-Loading

`pre_invocation.py` scans subagent prompts for slash-command syntax (e.g., `/debugging`) and auto-loads the corresponding `SKILL.md` from workspace, plugin, user config, or builtin skill directories. Skills are discovered under `skills/<name>/SKILL.md`.

## Agent skills

### Issue tracker

GitHub Issues. See `docs/agents/issue-tracker.md`.

### Triage labels

Default canonical triage roles (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context (`CONTEXT.md` + `docs/adr/`). See `docs/agents/domain.md`.

