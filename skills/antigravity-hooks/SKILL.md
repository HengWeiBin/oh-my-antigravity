---
name: antigravity-hooks
description: Concise reference for Google Antigravity lifecycle hooks (v2.38.0 / CLI v1.5.21+) and the oh-my-antigravity Python HookEngine. Use when configuring hooks.json, writing hook handlers, or debugging hook I/O.
---

# Google Antigravity Hooks Guide

> **Authoritative Specs**: Do not duplicate generic schemas here—consult the built-in guide (`~/.gemini/antigravity/builtin/skills/agy-customizations/docs/hooks.md`) and official docs (`https://antigravity.google/docs/hooks.md`) for full upstream details.

Hooks are synchronous `type: "command"` child processes (`sh -c` on Unix, `cmd /c` on Windows) communicating via camelCase **JSON on `stdin`/`stdout`**. Write diagnostics to `stderr` only, and **always exit `0`** (hooks fail open; non-zero exits are logged and ignored).

---

## 1. `hooks.json` Format & Discovery

**Locations**:
- **Workspace**: `<workspace>/.agents/hooks.json`
- **Global**: `~/.gemini/config/hooks.json` *(hooks in `settings.json` are NOT loaded)*
- **Plugin**: `<plugin_root>/hooks.json` *(must sit at plugin root, not `hooks/hooks.json`)*

**Canonical Named Hook Group Format**:
Every top-level key is a **named hook group** (e.g., `"oh-my-antigravity"`). **NEVER** wrap configurations in a legacy `"hooks": {...}` top-level key (`setup_hooks.py` explicitly rejects it). Each group supports `"enabled": true | false` (default `true`).

```json
{
  "oh-my-antigravity": {
    "enabled": true,
    "SessionStart": [{ "type": "command", "command": "uv run python ./scripts/session_start.py", "timeout": 5 }],
    "PreInvocation": [{ "type": "command", "command": "uv run python ./scripts/pre_invocation.py", "timeout": 8 }],
    "PreToolUse": [
      {
        "matcher": "^(write_file|edit_file|run_command)$",
        "hooks": [{ "type": "command", "command": "uv run python ./scripts/pre_tool_use.py", "timeout": 5 }]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "^(invoke_subagent|write_file|edit_file|read_file)$",
        "hooks": [{ "type": "command", "command": "uv run python ./scripts/post_tool_use.py", "timeout": 5 }]
      }
    ],
    "Stop": [{ "type": "command", "command": "uv run python ./scripts/stop.py", "timeout": 5 }]
  }
}
```

### Canonical Matcher Rules (`PreToolUse` / `PostToolUse`)
Matchers are regexes evaluated verbatim against **canonical Antigravity 2.0 tool names**—not retired aliases (`view_file`, `write_to_file`, `replace_file_content`):
- **File & Shell**: `read_file`, `write_file`, `edit_file`, `run_command`
- **Subagents**: `invoke_subagent`
- **MCP Tools**: `call_mcp_tool|mcp_.*`
- **Wildcards**: `""`, `"*"`, or `".*"` matches all tools.

---

## 2. Lifecycle Events & Contracts (`v2.38.0` / CLI `v1.5.21+`)

All `stdin` payloads include: `conversationId`, `hookEventName`, `workspacePaths`, `cwd`, `transcriptPath`, `artifactDirectoryPath`, `modelName`.

| Event | Structure | Key `stdin` Fields | `stdout` Contract |
|---|---|---|---|
| `SessionStart` | Flat `[handler]` | Common fields | `{"injectSteps": [...]}` |
| `PreInvocation` | Flat `[handler]` | `lastUserInput`, `invocationNum`, `initialNumSteps` | `{"injectSteps": [...], "terminationBehavior": "" \| "terminate"}` |
| `PostInvocation` | Flat `[handler]` | `lastUserInput`, `invocationNum`, `initialNumSteps` | `{"injectSteps": [...], "terminationBehavior": "" \| "force_continue" \| "terminate"}` |
| `PreToolUse` | Grouped `{matcher, hooks}` | `stepIdx`, `toolCall.{id, name, args}` | `{"decision": ..., "reason": ..., "permissionOverrides": [...], "overwrite": {...}}` |
| `PostToolUse` | Grouped `{matcher, hooks}` | `stepIdx`, `toolCall.{id, name, args}`, `error` | `{}` or `{"overwriteResult": "..."}` |
| `Stop` | Flat `[handler]` | `executionNum`, `terminationReason`, `error`, `fullyIdle`, `continuationActive` | `{}` or `{"decision": "continue", "reason": "..."}` |

### Critical Contract Rules
- **`PreToolUse` `decision`**:
  - `"allow"`: Delegates to the next hook / default policy (does **not** auto-approve unconditionally).
  - `"auto_approve"`: Skips confirmation prompts where allowed by admin/custom policy.
  - `"deny"`: Hard-blocks tool execution (`reason` returned to model as error).
  - `"ask"` / `"force_ask"`: Prompts user (`force_ask` bypasses "Always Allow" cache).
  - `"overwrite"`: Shallow top-level merge into `toolCall.args`; model receives a prefix notice naming rewritten keys. `"permissionOverrides"`: temporary grants (e.g., `["command(npm test)"]`).
- **`PostToolUse`**:
  - Returns `{}` to leave tool output untouched, or `{"overwriteResult": "<replacement>"}` (`""` blanks it; last matching hook wins). In `oh-my-antigravity`, `HookEngine` emits `{}` on `stdout` and routes warnings to `stderr`.
- **`SessionStart` / `PreInvocation` `injectSteps`**:
  - Use nested `{"systemMessage": {"systemMessage": "...", "metadata": {...}}}` (`ephemeralMessage` is deprecated). Set `metadata.user_markdown` to display inline Markdown to the user without sending it to the model.
  - **Persistence warning**: Injected steps persist in conversation history across turns—guard against multi-turn re-injection (e.g., state marker or one-shot check).
  - Block turns via `{"errorMessage": {"userMessage": "..."}}` + `"terminationBehavior": "terminate"`.
- **`Stop`**:
  - **ONLY `"decision": "continue"`** prevents stopping and re-enters the loop (with optional `"reason"`). `{}` or any other value allows normal stop. Always guard on `continuationActive` to prevent infinite loops.

---

## 3. `oh-my-antigravity` Hook Inventory & Architecture

**Entrypoints** (`scripts/`):
- `session_start.py`, `pre_invocation.py`, `pre_tool_use.py`, `post_tool_use.py`, `stop.py` (thin wrappers calling `HookEngine.run(LifecycleEvent.<EVENT>)`).

**Engine & Core Modules** (`scripts/hooks/`):
- `engine.py`: `BaseHook`, `HookPipeline` (isolates exceptions to `stderr`), `HookEngine` (payload parsing, `HookContext` building, decision priority merging, serialization).
- `models.py`: Frozen `HookContext`, mutable `HookResult`, `LifecycleEvent`, `AgentRole`.
- `permission.py` & `permission_hook.py`: Role-based `PreToolUse` gating (orchestrators cannot edit code; workers cannot touch plugin config or `.omo/`).
- `skill_resolver.py`: Resolves `/skill-name` commands in subagent prompts (`PreInvocation` `SubagentSkillAutoloaderHook`).
- `boulder.py`, `todo_continuation_enforcer.py`, `stop_plan_continuation.py`: Plan/todo state persistence and `Stop` continuation enforcement.
- `utils.py`: `setup_utf8_streams()`, `extract_user_prompt()`, `is_subagent_session()`, path helpers.
- Additional pipeline hooks in `scripts/hooks/`: `agent_usage_reminder.py`, `compaction_todo_preserver.py`, `init_project_dir_replacer.py`, `keyword_detector.py`, `edit_error_recovery.py`, `fsync_skip_warning.py`, `notepad_write_guard.py`, `write_existing_file_guard.py`, `comment_checker.py`, `empty_task_response_detector.py`, `plan_format_validator.py`, `subagent_verification_reminder.py`, `session.py`.

### Portable `hooks.json` vs `--setup-hooks`
- **Default**: Committed `hooks.json` uses portable relative commands (`uv run python ./scripts/<event>.py`), working cross-platform out of the box.
- **Local Pinning**: Pass `--setup-hooks` (`install.sh --setup-hooks` / `install.ps1 -SetupHooks`) or run `uv run python scripts/setup_hooks.py [--python <path>] [--plugin-dir <path>]` to render `hooks.template.json` with explicit paths. Use `--portable` to regenerate the portable form.

---

## 4. Platform Gotchas & Zero-Mock Testing

- **Process CWD vs Payload `cwd`**: Antigravity spawns hook processes with OS CWD set to `<plugin_root>` (where `hooks.json` lives), **NOT** the user's project. Resolve project files against `context.cwd` or `context.workspace_paths` from `stdin`. Use `PLUGIN_ROOT` / `PLUGIN_DATA` env vars for plugin assets/state.
- **Windows / PowerShell 5.1 / UTF-8**: Windows defaults to legacy codepages (`cp1252`), corrupting non-ASCII `stdin`/`stdout`. `HookEngine.run()` calls `setup_utf8_streams()` and `json.dumps(..., ensure_ascii=False)`. Never use `&&` in Windows PowerShell 5.1 commands or write UTF-16 BOM files.
- **In-Memory `HookContext` Testing**: Test hooks directly without subprocesses or mocks by constructing frozen `HookContext(...)` instances and calling `hook.execute(ctx)`, `HookPipeline([hook]).run(ctx)`, or `HookEngine.serialize_output(...)`:
  ```bash
  uv run pytest scripts/tests/
  ```
