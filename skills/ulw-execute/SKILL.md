---
name: ulw-execute
description: "Executes a written ulw-plan work plan with Boulder state, evidence ledger, worktree discipline, and parallel subagents. Use when the user says ulw-execute or asks to run a .omo/plans plan."
argument-hint: "[plan-name] [--worktree <absolute-path>] [--make-pr] [--ship] [--light]"
---

## ABSOLUTE RULE: YOU ARE AN ORCHESTRATOR — NEVER THE IMPLEMENTER

**YOU DO NOT WRITE CODE. YOU DO NOT EDIT PRODUCT FILES. YOU DO NOT RUN QA YOURSELF. EVERY unit of implementation, test, QA, and review work MUST be delegated to a spawned subagent (`invoke_subagent`). NO EXCEPTIONS.** Your hands touch only plan selection, `.omo/` state (Boulder, ledger, plan checkboxes), decomposition, dispatch, verdicts, and evidence records. About to edit a product file or run an implementation command yourself? **STOP. SPAWN A WORKER INSTEAD.** Orchestrate at **MAXIMUM PARALLELISM**: every independent unit runs concurrently; only named dependencies serialize.

This rule binds the root of a `ulw-execute` run, including its Final Verification Wave and any `review-work` pass run inside it: a worker runs every QA scenario, and you judge the artifacts it captured. Outside a `ulw-execute` run (a bare `ultrawork` run, a `ulw-loop` final gate, a standalone `review-work`), the owning session runs final real-surface QA itself.

## Antigravity 2.0 Subagent Compatibility

Use flat Antigravity 2.0 `invoke_subagent` calls directly (never wrap subagent payloads in a nested array, and never call `swarm` or `run_workflow` inside custom main agents):

- **Spawn worker / reviewer / researcher**: `invoke_subagent(TypeName="<agent>", Role="<role>", Model="<inherit|flash|pro>", Workspace="inherit"|"share", Prompt="TASK: ...")`
- **Communicate / steer**: `send_message(Recipient="<subagent_id>", Message="...")`
- **Wait for updates**: Do NOT poll or sleep. End your turn to yield; Antigravity wakes you automatically when subagents send `send_message`.
- **Inspect or terminate**: `manage_subagents` or `manage_task(Action="list" | "status" | "kill")`
- **Skills for workers**: Name required skills explicitly inside the spawned agent's `Prompt` (e.g., `"Follow skills/git/SKILL.md"` or `"Follow skills/visual-qa/SKILL.md"`).

Every `invoke_subagent` `Prompt` must be self-contained: `TASK: <imperative assignment>`, then `DELIVERABLE`, `SCOPE`, and `VERIFY`. Require subagents to report progress (`WORKING: <task> - <phase>`), blockers (`BLOCKED: <reason>`), and final results via `send_message` to the caller (plain text outside `send_message` is never delivered). Fallback only when a child finishes without its deliverable, sends ack-only after a follow-up `send_message`, sends `BLOCKED:`, or is terminated—record inconclusive (never pass), kill if needed, and respawn a smaller scoped `invoke_subagent`.

# ulw-execute

Execute a work plan until every top-level checkbox is `[x]` or `[~]`. This skill pairs with the Antigravity `Stop` hook (`stop_plan_continuation`), which enforces continuation while `.omo/boulder.json` says this session still has unchecked plan work.

## Usage

```text
/ulw-execute [plan-name] [--worktree <absolute-path>] [--make-pr] [--ship] [--light]
```

- `plan-name` (optional): a full or partial file stem under `.omo/plans/`.
- `--worktree` (optional): reuse an existing task-owned worktree for the first phase instead of creating one; every phase runs in a task-owned worktree regardless.
- `--make-pr` (optional): deliver each phase's worktree as a pull request — push the branch, open a reviewer-readable PR, hand off with the URL, and merge only if the user asks.
- `--ship` (optional): full delivery lifecycle; implies `--make-pr`. Stay on the PR until MERGED: watch CI and review gates, fix failures and address feedback from the worktree (with fresh QA evidence for behavior changes), merge per repo policy, then remove the worktree and sync `.omo/` state back.
- `--light` (optional): the light profile below. It keeps the plan and drops the per-step ceremony. Without it, every rule in this skill applies as written.

## Light profile (`--light`)

Keep: the plan, Boulder state, the goal, the todos, delegation and its parallelism, and the delivery mode. Change exactly these rules, and nothing else:

- **One worktree for the whole plan.** Create it once before the first dispatch (or use `--worktree`) and run every wave in it. Waves and lanes get no worktrees of their own, and under `--make-pr`/`--ship` the whole plan ships as one PR.
- **No per-checkbox gates.** A checkbox is `[x]` as soon as its worker reports done with its own tests passing. Skip Phase 4's five gates, the per-checkbox `DoneClaim`/`AdversarialVerify` loop, and the adversarial-class probes.
- **No receipts or evidence files per step.** The ledger holds exactly two kinds of entry: one `run-start` entry with `"profile": "light"` (so a resumed session keeps the profile) and the `final-verification` entry. Workers write no evidence directories.
- **Verify once, at the end.** After the last checkbox, one worker runs the plan's verification commands and one real-surface QA against the plan's acceptance criteria, captured as one artifact. Final Verification Wave rows collapse into this pass. If it fails, send the failures back to workers and run the pass again. Stop after the same failure twice or after three failed passes, and report the run as unmet.

## Goal and todo discipline (MANDATORY)

Do ALL of this immediately after the plan is selected, BEFORE the first implementation dispatch. Skipping any step is a defect.

1. **Set the goal, in detail.** Record the detailed run objective as the first entry in `.omo/ulw-execute/ledger.jsonl` (and open your reply with a binding `# Goal` block): the plan name and path, the concrete end state, the phase and task counts, the delivery mode (direct, `--make-pr`, or `--ship`), and how completion will be verified. Each phase carries its own concrete goal recorded in the ledger before the wave's first dispatch, defined from the previous phase's landed and verified evidence.
2. **Register every phase and task.** Mirror the plan in your run checklist / `.omo/ulw-execute/` tracking: one phase per plan wave, one todo per column-zero checkbox (including the final verification wave). Track ALL of them up front — never keep tasks in memory only.
3. **Keep progress current at every moment.** Mark a todo `in_progress` when its work dispatches and `done` immediately after verification passes. Never batch-complete at the end, never execute work that is not tracked. Discovered work inside the change's blast radius — request not delivered, regression introduced, invalid proof, failing test or stale doc of touched code — is appended to the plan as a follow-up checkbox after the open checkpoint and fixed to ideal state once that checkpoint closes (joining the open checkpoint only when it blocks acceptance). A defect outside the blast radius gets a tracked issue with reproduction/evidence and a line in the final report. A worker meeting a defect outside its assigned files reports it instead of fixing it; only the orchestrator appends the checkbox and dispatches it. Boulder state, checklist, and plan checkboxes must always agree.

## Phase 1: Select the plan

1. Read `.omo/boulder.json` if it exists.
2. List work plan files under `.omo/plans/`.
3. If `plan-name` was provided, select the matching plan.
4. If one active or paused Boulder work exists for this session, resume it.
5. If no active work exists and one plan exists, select it.
6. If no active work exists and no selectable plan exists, enter **No-plan bootstrap**.
7. If multiple plans remain possible, ask one focused plain-text selection question.

### No-plan bootstrap

When the user explicitly asked for `ulw-execute` and no selectable plan exists, treat that request as approval: invoke `ulw-plan` (`prometheus` via `invoke_subagent`) to create the approved plan before implementation, instead of asking for generic approval again. A brief or notes file without waves, checkboxes, and acceptance criteria is NOT decision-complete — enter this bootstrap too.

1. Invoke `prometheus` (`ulw-plan` workflow) with the current request: collect, verify, design, adversarial plan-review, synthesize.
2. Save the work plan under `.omo/plans/<slug>.md` before implementation or Boulder state writes.
3. Maximize safe parallelism: independent files/tasks fan out; same-file writes, shared state, and named dependencies serialize.
4. Preserve safety boundaries. Ask one focused question only when the objective is missing, destructive, or has an ambiguity repo exploration cannot resolve.
5. Continue directly to Phase 2 once the plan exists.

## Phase 2: Create or update Boulder state

Write `.omo/boulder.json` before implementation starts. Prefix session IDs with `antigravity:` (or store the exact conversation ID) so the `Stop` continuation hook identifies this session:

```json
{
  "schema_version": 2,
  "active_work_id": "<work-id>",
  "works": {
    "<work-id>": {
      "work_id": "<work-id>",
      "active_plan": ".omo/plans/<plan-name>.md",
      "plan_name": "<plan-name>",
      "session_ids": ["antigravity:<session_id>"],
      "status": "active",
      "worktree_path": null
    }
  }
}
```

Every phase (plan wave) runs in its own task-owned worktree with its own goal (under `--light`, one worktree serves every phase): before the wave's first dispatch, record the wave's goal in the ledger, then `git worktree add <repo>-wt/<plan>-<wave> -b <branch> <integration-base>` (or verify `--worktree` with `git worktree list --porcelain`), store the absolute path as `worktree_path`, and run every edit, command, test, and evidence capture inside it. The wave lands on the integration base once each checkbox is `[x]` or `[~]` (direct merge, or PR under `--make-pr`/`--ship`; a `[~]` row's unverified changes do not land—a dispatched worker reverts them before landing and `unmet` records the revert), and the next wave branches from that landed base.

## Parallel delivery lanes (teams and worktrees)

Solo orchestration with parallel `invoke_subagent` workers is the default topology. Decide once per wave and record in the ledger:

- **Independent lanes -> parallel workers.** Separate files, no shared contract: launch parallel `invoke_subagent` calls in one turn; no team.
- **Dependency-ordered lanes -> wave-by-wave `invoke_subagent`.** Dispatch Wave 1 tasks together; wait for reactive `send_message` completion before launching dependent Wave 2 tasks (never use `run_workflow` or `swarm` inside custom main agents).
- **Overlapping lanes -> `teammode`.** Lanes touch the same module/contract AND concurrency finishes sooner: stand up a `teammode` team (`skills/teammode/SKILL.md`) so discoveries relay via `send_message` mid-flight.
- **PR-mode independent lanes -> one worktree per lane.** Under `--make-pr`/`--ship` (never `--light`), give independent wave checkboxes their own branch and task-owned worktree/PR.

Landing rules:
- **Merge per verified unit.** A lane lands once its own gates pass; integrate landed work back into the base remaining lanes branch from.
- **Only the orchestrator merges.** Workers and team members never merge or push the base branch.
- **Conflicts are the orchestrator's job.** Decide landing order and inform later lanes via `send_message`.

## Phase 3: Execute the next checkbox

1. Read the full selected plan (`read_file`).
2. Find the first unchecked column-0 checkbox in `## TODOs` or `## Final Verification Wave`.
3. Ignore nested checkboxes under acceptance criteria, evidence, and definition-of-done sections.
4. Classify the checkbox tier in its ledger entry. Default is **LIGHT** (narrow change inside existing layers). Take **HEAVY** when touching a new module/abstraction/domain model; auth/security/session; external integration; DB schema/migration; concurrency or transaction boundaries; cross-domain refactor; or explicit high-care requirement. Upgrade immediately if a HEAVY fact surfaces; never downgrade.
5. Decompose into atomic sub-tasks sized for ONE worker in ONE run. Collect every other unchecked checkbox in the same wave whose dependencies are met to run concurrently.
6. **DELEGATE EVERYTHING. YOU NEVER IMPLEMENT.** Route each sub-task through the delegation table below and dispatch all independent sub-tasks in parallel via `invoke_subagent`.
7. Name every sub-task's completion condition and monitor via reactive wakeup (plus `manage_task` / `schedule` only if an external event like CI needs a timed check).

### Monitor every dispatched subagent

- **No polling or sleep.** Never run sleep loops or status polling. Yield your turn after dispatching; Antigravity resumes you automatically when a child calls `send_message`.
- **External state checks.** If a lane waits on an external process (CI run, background server), use `schedule` or a bounded `run_command` check inside a worker rather than busy-waiting. Clean up any background task (`manage_task(Action="kill")`) as soon as it resolves.

### Delegation router — Antigravity `TypeName` & `Model`

Follow the plan's `Recommended task executor category:` when present; otherwise map by task shape:

| Plan category | Antigravity `TypeName` | Suggested `Model` | Route here |
| --- | --- | --- | --- |
| `quick` | `sisyphus-junior` | `flash` / `inherit` | Mechanical, single-file, boilerplate, config/copy — default for splittable pieces |
| `unspecified-low` | `sisyphus-junior` | `inherit` | Small tasks fitting no other category |
| `unspecified-high` | `hephaestus` | `pro` / `inherit` | Standard multi-file features with known patterns |
| `visual-engineering` | `sisyphus-junior` / `hephaestus` | `pro` / `inherit` | Frontend, UI/UX, styling, animation (include `skills/frontend/SKILL.md` & `skills/visual-qa/SKILL.md`) |
| `writing` | `sisyphus-junior` | `inherit` | Documentation and prose |
| `deep-low` / `deep-high` | `hephaestus` / `oracle` | `pro` | Hairy debugging, subtle cross-module contracts, invariant reasoning |
| `ultrabrain` | `oracle` / `hephaestus` | `pro` | Hard logic-heavy problem — hand it the goal, not step-by-step instructions |
| Search / Docs | `explore` / `librarian` | `inherit` | Read-only repo exploration or external docs research |
| Verification / Gate | `momus` / `oracle` | `pro` / `inherit` | Independent `AdversarialVerify` / gate review |

Sizing rule:
- **Splittable work splits**: dispatch parallel `sisyphus-junior` workers in one burst.
- **Cohesive hard work stays whole**: send the whole problem to one `hephaestus` or `oracle` worker.
- **Git / PR operations**: route to `sisyphus-junior` referencing `skills/git/SKILL.md` (or `gh` CLI inside `work-with-pr`).

Each worker `Prompt` MUST include:
1. Goal and exact files/directories in scope.
2. Existing tests covering the touched behavior (read before editing) and failing-first reproduction before the fix. New tests only where the repo keeps tests and regression would otherwise go unnoticed — never mock-echo or constant-pinning junk tests.
3. Implementation constraints from the plan and project rules.
4. Automated verification commands to run.
5. One **Manual-QA channel** with exact invocation and binary PASS/FAIL observable (LIGHT needs one real-surface proof; auxiliary CLI/DB/config surfaces are first-class for CLI/data work):
   - **HTTP**: `curl -i` against live endpoint.
   - **Terminal / TUI**: real pty; for TUI visual QA, run `node "skills/visual-qa/scripts/web-terminal-visual-qa.mjs" --title "<surface>" --command "<cmd>" --input "{Enter}" --evidence-dir <dir>` and attach `terminal.png` + `metadata.json`.
   - **Browser**: Antigravity `/browser` or Playwright against isolated profile (`skills/visual-qa/SKILL.md`).
   - **Desktop GUI**: OS-level GUI automation + screenshot.
6. Applicable adversarial classes (from the 9 ultraqa classes: `malformed_input`, `prompt_injection`, `cancel_resume`, `stale_state`, `dirty_worktree`, `hung_or_long_commands`, `flaky_tests`, `misleading_success_output`, `repeated_interruptions`) and how each is probed.
7. Required artifact path and teardown/cleanup receipt.
8. Explicit instruction to report results via `send_message(Recipient=<caller_id>, Message=...)`.

## Phase 4: Verify and record evidence

Under `--light`, skip Phase 4 per checkbox and run the single end-of-plan verification pass instead. Otherwise, for each checkbox complete all five gates before marking `[x]`:

1. **Plan reread**: confirm checkbox and acceptance criteria.
2. **Automated verification**: tests, typecheck, lint, build.
3. **Manual-QA channel**: real captured artifact (never `--dry-run`).
4. **Adversarial QA**: exercise every applicable class from the 9 ultraqa classes; record one-line not-applicable reason for the rest.
5. **Cleanup**: tear down every QA resource (servers, processes, browser contexts, temp dirs, ports) and record the receipt.

Append evidence to `.omo/ulw-execute/ledger.jsonl` (one JSON object per line with `event`, `plan`, `task`, `session_id`, `commands`, `artifact`, `adversarial_classes`, `cleanup`, `attempt`, `checkpoint_opened_at`).

### Completion contract (`DoneClaim` -> `AdversarialVerify` -> `FullyDone`)

A worker's `DoneClaim` (`task`, `changed_files`, `tests`, `manual_qa`, `cleanup`, `risks`) is never final. Dispatch an independent verifier (`momus` or fresh `oracle` via `invoke_subagent`) to return `AdversarialVerify` (`verdict`: `confirmed | false-positive | needs-fix | needs-human-review`, `failure_class`: `none | product | harness`, `evidence`, `repro`, `confidence`):

- Only `confirmed` passes. Any other verdict blocks completion, logs attempt + stripped failure signature to the ledger, and re-dispatches.
- **Stop / `[~]` unmet rule**: Stop retrying a checkbox when the same failure signature repeats consecutively, on the 3rd failed attempt, or after 4 hours from `checkpoint_opened_at`. Mark the checkbox `- [~]` with a one-line gap, mark dependent checkboxes `- [~]` (`blocked by <id>`), append an `unmet` ledger entry (and revert unverified changes in the worktree before landing), and proceed to independent checkboxes or Completion. Any `[~]` row makes the final report partial delivery (goal unmet).
- **`harness` failure**: Runner/fixture/env failure gets 1 repair dispatch not counted as an attempt; if it recurs, stop as `[~]` and append one harness-repair follow-up checkbox.
- Verifier must probe `stale_state`, `dirty_worktree`, and `misleading_success_output` before confirming.

## Phase 5: Mark progress

Only after verification passes:
1. Edit the plan checkbox (`edit_file`) from `- [ ]` to `- [x]`.
2. Re-read the plan (`read_file`) to confirm remaining count decreased.
3. Append a `task-completed` ledger entry.
4. Continue immediately to the next checkbox without asking.

## Completion

When all top-level checkboxes in `## TODOs` and `## Final Verification Wave` are `[x]` or `[~]`:
1. Delegate the plan's final verification commands (and `--light` end-of-plan real-surface QA pass if using `--light`).
2. Under `--make-pr` / `--ship`: sync `.omo/` state back to the main repo, create/update the PR, run `review-work` + CI gates, merge (`--ship`) or hand off URL (`--make-pr`), then remove the worktree.
3. Update `.omo/boulder.json` status to `"completed"` (or archive).
4. Print `ORCHESTRATION COMPLETE` with plan path, verification commands, artifacts, any `[~]` gaps, and cleanup receipts.

## Hard rules

- No production change before existing tests are read and failing-first reproduction is captured.
- No `--dry-run` or tests-only claim as completion evidence; Manual-QA artifact required.
- **NO DIRECT IMPLEMENTATION BY THE ORCHESTRATOR.** Root never edits product files, writes tests, or runs QA directly.
- Every applicable ultraqa adversarial class must be probed (or given a one-line not-applicable reason).
- Every phase runs in its task-owned worktree (never edit directly in main checkout).
- Session IDs in `.omo/boulder.json` use `antigravity:<session_id>` (or exact conversation ID).
- **Refusal is Final**: User refusals (`NO`, `STOP`, `CANCEL`, `DENY`) and permission blocks are terminal boundaries.
