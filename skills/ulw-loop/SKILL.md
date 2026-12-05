---
name: ulw-loop
description: Goal-like loop that uses ultrawork mode to decompose work into systematic, evidence-bound steps.
metadata:
  short-description: Goal-like ultrawork loop for systematic decomposition
---

# ulw-loop

Use this skill when the user asks for `ulw-loop`, `ulw`, durable goal execution, evidence-led work, manual QA, or checkpointed long-running delivery.

This skill is intentionally compact. The full workflow lives in `references/full-workflow.md`. Read only the sections needed for the current phase, then execute them exactly.

## Required First Steps

1. Open `references/full-workflow.md`.
2. Read through **Bootstrap** (including its tier triage), **Execution Loop**, the **Manual-QA channels** table, and the **Stop Rules** before running any ULW command or recording evidence.
3. Open `references/define-goal.md` and register the run's goal by it. Goal creation is NEVER skipped: shape the objective and every success criterion by that reference before any implementation.
4. If the task has code edits, tests, QA, or commit work, follow the full workflow's delegation and evidence rules. Tests alone never prove done.

## Non-Negotiables

- Use the ulw-loop CLI state under `.omo/ulw-loop`; do not hand-edit goal state.
- After any compaction or context loss, re-read brief + goals + ledger FIRST plus `omo ulw-loop status --json`, then resume; never re-plan from scratch.
- If `omo ulw-loop create-goals` says the existing aggregate is already complete, start unrelated new work with a fresh `--session-id <new-id>` instead of steering or forcing the completed default state. Use `--force` only to intentionally overwrite completed evidence.
- Every success criterion needs observable evidence from a real surface: a channel (terminal/TUI via the xterm.js web terminal, HTTP, browser, computer-use) or, for CLI- or data-shaped criteria, an auxiliary surface (CLI stdout, DB diff, parsed config dump).
- Evidence is bound to its capture commit; a later fix, rebase, or merge makes it stale — re-run at the current HEAD and re-record, never relabel or regenerate. Record only after cleanup receipts exist.
- Delegate code edits, test writes, fixes, and QA execution to right-sized Antigravity subagents (`invoke_subagent`) when the workflow requires it.
- Every `invoke_subagent` `Prompt` starts with `TASK:`, then names `DELIVERABLE`, `SCOPE`, and `VERIFY`; put role, specialty instructions, and any required skill names directly inside `Prompt`.
- Plan (`prometheus`) and reviewer (`momus`) agents may run for a long time; spawn them via `invoke_subagent` and keep doing independent root work, then yield your turn so Antigravity delivers replies automatically via `send_message` (do not poll).
- For work likely to exceed one turn, require the child to send `WORKING: <task> - <current phase>` via `send_message` before long reading, testing, or review passes, and `BLOCKED: <reason>` only when it cannot progress.
- Track spawned subagent IDs locally. Plain output outside `send_message` is never delivered to the caller; reactive wakeup signals progress automatically.
- While children run, surface the active subagent count, agent names, and latest `WORKING:` phase.
- Fallback only when the child completes without the deliverable, sends ack-only after a follow-up `send_message`, explicitly sends `BLOCKED:`, or is no longer running. Then record inconclusive, terminate via `manage_subagents` / `manage_task`, and respawn a smaller scoped `invoke_subagent` task with the missing deliverable.
- Use the `git` skill for git-tracked edits: inspect recent and touched-path commit history, then commit each verified work unit atomically in the repository's observed language, scope, and message style with only that unit's files staged.
- **Refusal is Final**: User refusals (NO, STOP, CANCEL, DENY) and tool/permission blocks are terminal boundaries for that operation. Never attempt workarounds via alternative tools, shell commands, or subagents; acknowledge immediately and report.

## Team mode: decide it, do not default to it

Solo execution with parallel background subagent workers (`invoke_subagent`) is the default. Team mode (`teammode` skill — coordinated `invoke_subagent` + `send_message`) adds per-member briefing, shared-state, and relay overhead, so it must be paid for by the work's shape. Decide ONCE, when the plan's work units are known, and record the verdict plus its reason in the notepad.

Stand up a team when BOTH hold:

1. **The units' scopes overlap in a way you cannot cleanly cut.** They touch the same module, contract, or migration, so one unit's discovery changes what another should do. Fire-and-forget workers cannot exchange that mid-flight; teammates can, because the lead relays it.
2. **Running them at the same time actually finishes sooner.** The units are each substantial and none is merely waiting on another's output. Two units where the second only consumes the first's result are a sequence, not a team.

When the units are genuinely independent — separate files, no shared contract — spawn parallel background subagents via `invoke_subagent` instead and avoid the team coordination overhead entirely. When the work is one cohesive unit, keep it in this session — delegating only the code edits, test writes, fixes, and QA executions the rule above requires. Overlap alone is not enough: near-identical units that would collide on the same lines are faster done in sequence by one worker.

Under team mode, isolate and land per unit:

- **One git worktree per member**, never a shared checkout — concurrent members editing one working tree corrupt each other's diffs and evidence. Give each member its own branch off the base and its own worktree path. Apply the same resource rules when creating member worktrees.
- **Merge per work unit, as each unit is verified.** A member's unit lands when its own evidence is captured and its gates are green; it does not wait for the slowest sibling. Integrate each merged unit back into the base the others branch from, so overlapping members rebase onto real merged work rather than guessing at it.
- **Conflicts are the lead's job.** When two members' units touch the same lines, the lead decides the order they land and tells the later member what changed; members never resolve a sibling's conflict blind.

## Antigravity Tool Mapping

In Google Antigravity, we coordinate subagents using the native `invoke_subagent` tool. The mapping of intents to tools is as follows:

| Intent | Antigravity tool to use |
| --- | --- |
| Spawn a worker | `invoke_subagent(TypeName="sisyphus-junior", Role="<role>", Workspace="inherit", Prompt="TASK: ...")` |
| Re-task or communicate | `send_message(Recipient="<conversation-id>", Message="...")` |
| Wait for updates | Not needed. Stop calling tools to yield execution; the system notifies you automatically via `send_message`. |
| List or terminate | `manage_subagents` or `manage_task(Action="list" | "status" | "kill")` |

When a task needs specialized skills (e.g. `review-work`, `visual-qa`, `git`), name those skills explicitly in the spawned agent's `Prompt` (or reference their `skills/<name>/SKILL.md` path).
