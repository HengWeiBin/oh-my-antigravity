---
name: antigravity-subagents
description: Reference guide for defining, configuring, and orchestrating sub-agents in Google Antigravity 2.0. Covers discovery precedence, complete YAML frontmatter, canonical tool whitelists, issue #1942 limitations, and lifecycle rules.
---

# Google Antigravity Sub-Agents Guide

Sub-agents let orchestrators delegate isolated tasks with scoped tools, permissions, and system prompts. For `/swarm` and `/run-workflow` runtime usage, consult their built-in skills rather than duplicating manuals here.

---

## 1. Discovery Precedence, Reserved Names & `@mention` Scope

Antigravity resolves agent definitions (`<name>.md` or `<name>/agent.md`) from highest to lowest precedence:

1. **Personal customization**: `people/{user}/.agents/agents/` *(when `personal_customization_dir` is configured)*
2. **Workspace**: `.agents/agents/` and `.agents/agents.json`
3. **Global**: `~/.gemini/config/agents/` and `~/.gemini/config/agents.json`
4. **Plugin**: `plugins/<plugin_name>/agents/`
5. **Built-in**: Application-bundled agents

**Reserved Built-in Names** (never reuse for custom agents—prefix custom names to avoid clashes):
- `self`, `browser`, `research`, `deepagent`, `review-agent`

**Invocation & `@mention` Scope Differences**:
- **Tool (`invoke_subagent`)**: Programmatic delegation by parent agents/orchestrators.
- **CLI**: `agy agents` lists available agents; `agy --agent <name>` starts a session with a `mainAgent: true` agent.
- **Direct `@mention`**:
  - **Antigravity App**: The `@` menu does **not** include subagents.
  - **Antigravity CLI**: `@<subagent>` **only** messages already-started subagents (e.g., `Running` or `Idle` threads); it does not cold-start unlaunched definitions.

---

## 2. Complete Official YAML Frontmatter Specification

Static agent files begin with `---` YAML frontmatter. All 16 official fields:

| Field | Type | Default / Notes | Description |
|---|---|---|---|
| `name` | `string` | **Required** | Unique agent identifier (`invoke_subagent`, `--agent`, `@mention`). |
| `description` | `string` | **Required** | Role, triggers, and capabilities used by orchestrators for routing. |
| `mainAgent` | `boolean` | `true` | Allows selection as primary session agent (`--agent <name>` / UI picker). |
| `subagent` | `boolean` | `true` | Allows spawning via `invoke_subagent`. Set `false` for main-only controllers. |
| `model` | `string` | `inherit` | `inherit`, `flash`, `flash_lite`, `pro`, or model ID (keep definitions tier-agnostic). |
| `commandExecutionPolicy` | `string` | `sandbox` | Shell auto-run policy: `sandbox`, `auto`, `eager`, or `off`. |
| `tools` | `string[]` | Context-dependent | Explicit whitelist of canonical tool names (see Section 3). |
| `skills` | `string[]` | `[]` | Skill names/paths pre-loaded into the agent context. |
| `inheritMcp` | `boolean` | `true` | Inherit parent MCP servers (`enable_mcp_tools` is only for `define_subagent`). |
| `inheritCustomizations` | `boolean` | `true` | Inherit project rules, system instructions, and workspace customizations. |
| `hooks` | `object` | Optional | Agent-scoped lifecycle hooks (`PreToolUse`, `PostToolUse`, `Stop`, etc.). |
| `agents` | `string[]` | Optional | Restrict which subagents this agent is allowed to invoke. |
| `rules` | `string[]` | Optional | Explicit rule files/paths attached to this agent. |
| `excludeDefaultComponents` | `boolean` | `false` | Opt out of default inherited rules/skills/components. |
| `permissionMode` | `string` | `default` | Baseline permission mode (e.g., `default`, `acceptEdits`, `plan`, `auto`). |
| `hidden` | `boolean` | `false` | Hide agent from interactive selection menus while keeping programmatic access. |

> **Runtime vs Frontmatter**: `workspace` (`inherit` | `share` | `branch`) is a runtime parameter on `invoke_subagent`, **never** a YAML frontmatter field.

---

## 3. Canonical `tools:` Rules & Validation Hang Prevention

**Always declare `tools:` explicitly.** Omitting `tools:` behaves inconsistently across contexts—yielding only a small read-only default set per `migrate-agent-settings`, versus full/all tools in some plugin docs. Never rely on implicit defaults.

**Canonical Antigravity 2.0 Tool Names** for `tools:`:
- **Files & Execution**: `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task`
- **Search**: `search_web` *(plus `grep_search`, `list_dir`, `find_by_name`, `read_url_content` when needed)*
- **Subagent Coordination**: `invoke_subagent`, `manage_subagents`, `define_subagent`, `send_message` *(`send_message` is always auto-granted to subagents)*

> [!CAUTION]
> **Tool Validation Hang & Name Conflicts**:
> 1. **Unmapped or misspelled names** (e.g., `bash`, `sh`, `rg`, `glob`, `read_url`, or `call_mcp_tool`) cause subagent startup validation to **hang indefinitely** without a parse error. Use `inheritMcp: true` for MCP tools—never list `call_mcp_tool` in `tools:`.
> 2. **NEVER mix retired aliases with canonical names**: Do not list `view_file` with `read_file`, `write_to_file` with `write_file`, or `replace_file_content` / `multi_replace_file_content` with `edit_file`—executor construction fails with a tool name conflict.
> 3. **Active Workspace Dependency**: Antigravity strips filesystem tools from subagents if no active workspace root is open.

---

## 4. Known Limitation: Custom `mainAgent: true` Host Tools (`#1942`)

Per `https://github.com/google-antigravity/antigravity-cli/issues/1942`, custom agents with `mainAgent: true` currently drop five built-in host tools (only `schedule` remains):
- `run_workflow`
- `swarm`
- `ask_question`
- `search_marketplace`
- `list_plugin_accounts`

**Workaround Rules**:
- **NEVER** list those 5 tools in a custom agent's `tools:` frontmatter.
- Inside custom main agents, orchestrate parallel work using `invoke_subagent` + `send_message`.
- Switch to the **Default Main Agent** whenever `/run-workflow` or `/swarm` is required.

---

## 5. Lifecycle, Isolation & Communication

- **3 Lifecycle States**:
  1. `Running`: Actively reasoning or calling tools (halt via GUI **Stop Subagent** or `k` in CLI `/agents`).
  2. `Idle`: Turn finished, context kept in RAM; wakes automatically on `send_message`, CLI `@subagent`, or timer.
  3. `Killed`: Permanently terminated; ephemeral workspaces torn down, transcripts/artifacts preserved.
- **Communication**: Subagents **MUST** report results via `send_message(Recipient=<caller_id>, Message=...)`—plain output outside `send_message` is not delivered to the parent. Never poll with sleeps; reactive wake-up resumes automatically.
- **Nesting Limit**: Maximum **10 nesting levels** beneath the root agent. Prefer flat fan-out over deep recursion.
- **Permission Inheritance & Bubbling**: Subagents inherit parent terminal prefixes, filesystem bounds, and sandbox mode. Actions exceeding automatic grants bubble a prompt up to the user UI while the subagent waits.
- **Workspace Modes (`invoke_subagent` `Workspace`)**:
  - `inherit` *(default)*: Operates directly in the parent's workspace directory.
  - `share`: Creates a working copy sharing repository storage (concurrent edits without branch collisions).
  - `branch`: Creates an isolated clone/branch for experimental or speculative changes.
- **CLI Controls**: `/agents` (inspect thoughts/tools with `Enter`, kill with `k`), `/tasks` (background shell tasks), `Alt+J` (jump to subagent awaiting approval), `Ctrl+K` (inline fast-approve).

---

## 6. Canonical Production Agent Template

```markdown
---
name: worker-specialist
description: Scoped implementation worker for editing files and verifying changes with tests.
mainAgent: false
subagent: true
model: inherit
commandExecutionPolicy: sandbox
inheritMcp: true
inheritCustomizations: true
tools:
  - read_file
  - edit_file
  - write_file
  - run_command
---

<identity>
You are a focused implementation engineer. Inspect real files before editing and stay strictly within assigned paths.
</identity>

<workflow>
1. Read target files and tests with `read_file` before making assumptions.
2. Apply minimal, targeted changes via `edit_file` or `write_file`.
3. Verify changes with `run_command` (tests, linter, type check) and re-read modified files.
</workflow>

<termination>
Deliver a concise summary of modified files and exact verification results to the parent via `send_message`, then stop.
</termination>
```
