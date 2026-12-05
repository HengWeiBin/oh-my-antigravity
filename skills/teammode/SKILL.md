---
name: teammode
description: "Parallel subagent orchestration for Antigravity: run multiple cooperating workers in parallel using native invoke_subagent, send_message, and manage_subagents. The main session acts as the conductor. Triggers: team mode, teammode, make a team, run as a team, team of agents, parallel threads, archive the team."
---

# Teammode

Run multiple cooperating subagents under one leader session in Google Antigravity using native `invoke_subagent`, `send_message`, and `manage_subagents` (plus `manage_task`).

## When to use a team (and when to use plain subagents instead)

Use a **TEAM** when EITHER holds:
- the work does NOT split into perfectly isolated pieces, so members need to exchange findings and react to each other; or
- one task needs broad parallel exploration under a fixed, already-clear goal.

Use **isolated fire-and-forget subagents** (`invoke_subagent` without team overhead) when:
- slices are completely independent with zero coordination needed; or
- the goal itself is still ambiguous (resolve direction with `ulw-plan` first).

## Antigravity Native Transport

Tell the user in one line:
- `Teammode transport: Antigravity native (invoke_subagent + send_message + manage_subagents).`

Note on `#1942`: Never rely on `swarm` or `run_workflow` inside custom main agents. Use parallel `invoke_subagent` calls + `send_message` directly.

## You are the leader — orchestrate, do not implement

The main session is ALWAYS the team leader. Split work into concrete non-overlapping slices, maintain situational awareness, relay cross-member updates, verify deliverables, and handle integration. Never edit product files yourself while leading a team—assign every slice to a member.

## Compose by part, ownership, or perspective — not by job title

A team is ALWAYS **2 or more** members (never a single-member team). Define each member by a concrete slice:
- `focus`: exact files, component, or question owned
- `lens`: `area`, `ownership`, or `perspective`
- `--name`: short distinct label (e.g. `api-routes`, `auth-tests`)
- `--agent-type`: Antigravity agent type (e.g., `sisyphus-junior`, `hephaestus`, `explore`, `librarian`, `oracle`)

## Run the bundled state script — never hand-write `team.json`

Replace `<skill-root>` with this skill's directory (`node` or `bun` works on Windows, macOS, and Linux):

```text
node "<skill-root>/scripts/team.mjs" init            --name "<team>" --session-name "<session>" [--session <id>] [--leader-id <conv_id>] [--worktree] [--base-branch dev]
node "<skill-root>/scripts/team.mjs" add-member      --team <session_id> --id A --name "<short role>" [--agent-type sisyphus-junior] --focus "<slice>" --lens area|ownership|perspective --deliverable "<...>" [--branch <branch>]
node "<skill-root>/scripts/team.mjs" bind-agent      --team <session_id> --id A --agent-id <subagent_id> [--cwd <path>] [--worktree-path <path>]
node "<skill-root>/scripts/team.mjs" member-prompt   --team <session_id> --id A
node "<skill-root>/scripts/team.mjs" set-status      --team <session_id> --id A --status reported|blocked|active|archived [--note "<...>"]
node "<skill-root>/scripts/team.mjs" worktree-add    --team <session_id> --id A [--base-branch <branch>]
node "<skill-root>/scripts/team.mjs" worktree-remove --team <session_id> --id A [--force]
node "<skill-root>/scripts/team.mjs" integrate       --team <session_id> [--id A]
node "<skill-root>/scripts/team.mjs" archive         --team <session_id> [--id A] [--note "<...>"]
node "<skill-root>/scripts/team.mjs" delete          --team <session_id> [--force]
node "<skill-root>/scripts/team.mjs" status          --team <session_id>
```

`init` creates `.omo/teams/<session_id>/` with `team.json`, `guide.md`, and `artifacts/`. All mutating subcommands take a per-team lock and regenerate `guide.md`.

## Spawn and bind members with flat `invoke_subagent`

Add all planned members (`>= 2`) first, create worktrees if needed (`worktree-add`), then spawn members concurrently using **flat** `invoke_subagent` calls (one call per member; never wrap in a nested array):

```text
invoke_subagent(
  TypeName="sisyphus-junior",
  Role="<member A name>",
  Model="inherit",
  Workspace="inherit",   // or "share" for isolated worktree copy
  Prompt="<output of team.mjs member-prompt --team <id> --id A>"
)
```

Capture each returned subagent conversation ID and run `bind-agent --team <id> --id A --agent-id <returned_id>`. If members need peer IDs after all are bound, broadcast the peer ID map via `send_message`.

## Communication & lifecycle

Antigravity wakes the leader automatically when a subagent calls `send_message`—**never poll in a loop**.

- **Subagent -> Leader**: `send_message(Recipient=<leader_id>, Message=...)` (plain text outside `send_message` is never delivered).
- **Leader -> Subagent**: `send_message(Recipient=<subagent_id>, Message=...)` only when delivering new context, unblocking, relaying peer results, or resolving a prolonged stall.
- **Peer -> Peer**: `send_message(Recipient=<peer_subagent_id>, Message=...)` using IDs from `team.json`.
- **Lifecycle**: inspect or terminate subagents via `manage_subagents` (or `manage_task` with `Action="list" | "status" | "kill"`).

Team-internal traffic stays English; user-facing replies match the user's language. Hand off large memos/diffs via `.omo/teams/<session_id>/artifacts/` and reference by path.

## Worktrees — isolate colliding edits

Whenever two members would edit overlapping files, run `worktree-add --team <id> --id <member>` before spawning (or switch running members via `send_message`). Each member edits and commits only inside its own worktree. Merge completed branches with `integrate --team <id>` (always `--no-ff` merge commit, never squash/rebase), resolve any conflicts, then run `worktree-remove`.

## Run a `ulw-plan` in parallel

When executing `.omo/plans/<slug>.md`:
- Map each independent todo in a wave to one member (`focus` = files/scope, `deliverable` = acceptance criteria + QA).
- Hold dependent todos until blocking members report via `send_message`.
- Isolate overlapping file scopes with `worktree-add` or `Workspace="share"`.

## Archive, delete, and cleanup

Disband the team once work is verified and integrated:
1. Notify members via `send_message` and preserve any needed outputs in `artifacts/`.
2. Terminate running subagents via `manage_subagents` / `manage_task(Action="kill")`.
3. Run `archive --team <id>` and `worktree-remove` for any worktrees.
4. Run `delete --team <id>` after archival is complete (stop and ask before `--force` deleting an active team).

## Stop rules

- Stop and ask before deleting an unarchived team with active members.
- **Refusal is Final**: User refusals (`NO`, `STOP`, `CANCEL`, `DENY`) and tool/permission blocks are terminal boundaries—never bypass via alternative tools or subagents.
