---
name: review-work
description: "Post-implementation gate review: run manual QA on the real surface yourself, then launch ONE gate reviewer (never a panel) to audit goal, constraints, code quality, security, missed context, and QA evidence. Use before a PR handoff or when the user explicitly asks to review completed work."
---

## Antigravity 2.0 Subagent Compatibility

Use flat Antigravity 2.0 `invoke_subagent` calls directly (never wrap subagent payloads in a nested array, and put any required skill instructions inside `Prompt` rather than legacy wrapper arguments):

- **Spawn gate reviewer or QA worker**: `invoke_subagent(TypeName="momus"|"oracle"|"sisyphus-junior", Role="<role>", Model="pro"|"inherit", Workspace="inherit", Prompt="TASK: ...")`
- **Communicate / follow up**: `send_message(Recipient="<subagent_id>", Message="...")`
- **Wait for updates**: Do NOT poll or sleep. End your turn to yield; Antigravity delivers replies automatically via `send_message`.
- **Inspect or terminate**: `manage_subagents` or `manage_task(Action="list" | "status" | "kill")`

Review lanes are leaf agents: a gate reviewer reads, evaluates, and judges inline and never spawns sub-reviewers of its own. Reviewers are one-shot: a re-review after fixes is a fresh `invoke_subagent` scoped to the delta diff and updated QA evidence—never send fixes as a follow-up to a previous reviewer carrying stale context. Require `WORKING: <task> - <phase>` via `send_message` before long passes and `BLOCKED: <reason>` only when progress stops; plain text outside `send_message` is never delivered to the caller.

# Review Work - Gate Review Orchestrator

Review completed implementation work through exactly two lanes: your own hands-on manual QA on the real surface, and ONE gate reviewer subagent that audits the whole change set against the goal, the constraints, and your QA evidence. The review passes only when the QA matrix has no failing row AND the gate reviewer returns `APPROVE`.

One reviewer, not a panel. A single gate reviewer holding the full context (goal, diff, history, QA evidence) catches what a fan-out of narrow reviewers misses between their seams, and costs one agent instead of five. Never add review lanes; widen the gate reviewer's checklist instead.

| Lane | Who runs it | Question it answers |
|------|-------------|---------------------|
| Manual QA | You, the orchestrator, on the real surface | Does it actually work? |
| Gate review | One gate reviewer subagent (`oracle` or `momus`) | Did we build what was asked - correctly, safely, well, and without missing context? |

---

## Phase 0: Gather Review Context

Before running anything, collect these inputs. Extract from conversation history first - the user's original request, constraints discussed, and decisions made are usually already in the thread. Only ask in plain text if truly missing.

<required_inputs>

- **GOAL**: The original objective. What was the user trying to achieve? Pull from the initial request in this conversation.
- **CONSTRAINTS**: Rules, requirements, or limitations. Tech stack restrictions, performance targets, API contracts, design patterns to follow, backward compatibility needs.
- **BACKGROUND**: Why this work was needed. Business context, user stories, related systems, prior decisions that informed the approach.
- **CHANGED_FILES**: Auto-collect via `git diff --name-only HEAD~1` or against the appropriate base (branch point, specific commit).
- **DIFF**: Auto-collect via `git diff HEAD~1` or against the appropriate base.
- **FILE_CONTENTS**: Full content of each changed file plus neighboring files showing established patterns. Required verbatim when spawning `oracle` (which has read-only/context-bound inputs); when spawning `momus` with workspace read access, pass paths + diff.
- **RUN_COMMAND**: How to start/run the application (`package.json` scripts, `Makefile`, `pyproject.toml`, `docker-compose.yml`).
- **CONTEXT_MINING**: What git history and trackers say about this area (collected below).

</required_inputs>

Review PRs and branches from a dedicated review worktree only: create or attach one with `git worktree add <path> <branch>` before collecting changed files, diff, file contents, or running checks, then immediately lock it with `git worktree lock <path> --reason "review:<pr-or-branch>"`. The main worktree is read-only context; never checkout, test, or edit the review branch there.

**Auto-collection sequence:**

```bash
# 1. Get changed files
git diff --name-only HEAD~1  # or: git diff --name-only main...HEAD

# 2. Get diff
git diff HEAD~1  # or: git diff main...HEAD

# 3. Mine the context the implementation may have missed (keep output short)
git log --oneline -20 -- <each changed file>            # recent changes and their reasons
git log --all --oneline --grep="<keywords from goal>"    # related commits, reverts
gh issue list --search "<keywords>" --state all           # related issues (when gh is available)
gh pr list --search "<keywords>" --state all              # related PRs and their review comments
rg -n "TODO|FIXME|HACK" <changed files>                   # warnings left by previous authors
```

Record `CONTEXT_MINING` as a short list: `source -> finding -> why it matters for this change`. If anything critical is ambiguous, ask ONE focused plain-text question - not a checklist.

---

## Phase 1: Manual QA (you run it)

You are the QA lane. Do not delegate hands-on QA to a subagent: the orchestrator owns the real-surface proof, exactly as the `ulw-loop` final gate records `manualQa` under the main session. One exception: inside a `ulw-execute` run, whose root never runs QA itself, dispatch these scenarios to one QA worker (`sisyphus-junior`) and build the matrix from the artifacts it captures.

1. **Reuse first.** If this session already captured real-surface evidence for the FINAL tree (an `ultrawork` or `ulw-loop` evidence directory, a `visual-qa` verdict on this same build), consume it as QA rows instead of re-running. A fix committed after a capture stales that capture: re-run the rows it covered.
2. **Pick the channel that faithfully exercises the surface** and capture the artifact:
   - **HTTP**: `curl -i` (or a Playwright API request context) - status line, headers, body.
   - **CLI / TUI**: a real pty - drive the command and keep the transcript; for color or layout evidence render through `skills/visual-qa/scripts/web-terminal-visual-qa.mjs`, never a `tmux capture-pane` dump.
   - **Web**: Antigravity `/browser` or Playwright (see `skills/visual-qa/SKILL.md` / `skills/ultimate-browsing/SKILL.md`) - owned isolated profile for unauthenticated pages, attached session when login is needed; never clone or launch against the user's live profile. Capture action log plus screenshot.
   - **Desktop / GUI**: OS-level automation against the running app - action log plus screenshot.
   - **Library / SDK**: a script that imports and exercises the public API - transcript.
   - **Data-shaped work** (migrations, configs, generated files): the resulting artifact itself, diffed or dumped.
3. **Cover at least**: the happy path the goal names, the riskiest edge (empty, boundary, malformed, or concurrent input), and one regression on adjacent behavior the change could have broken. Add a row for every stated success criterion.
4. **Build the QA matrix** - one row per scenario:

| # | Scenario | Exact command / action | Expected | Observed | Verdict | Artifact |
|---|----------|------------------------|----------|----------|---------|----------|

A row without an artifact path is not `PASS`. If the application cannot even start, that is an immediate `FAIL`.

Any `FAIL` ends the review here: report **REVIEW FAILED** with the failing rows and skip the gate reviewer - reviewing code that does not work wastes the reviewer. Fix first, then re-enter at Phase 0 with the delta.

---

## Phase 2: Launch the Gate Reviewer (one agent)

Launch exactly ONE gate reviewer (`oracle` or `momus`) via `invoke_subagent`, then keep doing independent root work (teardown prep, report scaffolding) while it runs.

`oracle` receives everything inline (`DIFF` + `FILE_CONTENTS` + `CONTEXT_MINING` + `QA MATRIX`). If using `momus` with read tools, still paste the diff and QA matrix and pass file paths.

```text
invoke_subagent(
  TypeName="oracle",
  Role="Post-implementation gate reviewer",
  Model="pro",
  Workspace="inherit",
  Prompt="""
TASK: act as the final gate reviewer. Do not edit code or spawn subagents. Report your structured verdict via send_message to the caller.

<review_type>GATE REVIEW</review_type>

<original_goal>
{GOAL - paste the user's original request and any clarifications}
</original_goal>

<constraints>
{CONSTRAINTS - every rule, requirement, or limitation discussed}
</constraints>

<background>
{BACKGROUND - why this work was needed, broader context}
</background>

<changed_files>
{CHANGED_FILES - list of modified file paths}
</changed_files>

<file_contents>
{FILE_CONTENTS - full content of every changed file plus neighboring files that show existing patterns; or paths if reviewer has read_file}
</file_contents>

<diff>
{DIFF - the actual git diff}
</diff>

<context_mining>
{CONTEXT_MINING - git history, related issues and PRs, docs and config that reference the changed behavior, warnings from previous authors}
</context_mining>

<manual_qa_matrix>
{QA MATRIX - every row with its artifact path}
</manual_qa_matrix>

Role: final gate reviewer. Assume every success claim is unverified until you verify it from the artifacts: executors can be wrong, tests can be too narrow, success prose can be misleading.

Review from the user's perspective first, then work the checklist:
1. **Goal completeness**: break the goal into every sub-requirement (explicit AND implied). Mark each ACHIEVED / MISSED / PARTIAL with code evidence.
2. **Constraint compliance**: list every constraint and verify each with specific evidence. A violated constraint is a blocker.
3. **Behavioral correctness**: trace 3+ representative scenarios and 5+ edge cases (empty, boundary, malformed, concurrent, failure paths). Logic errors, off-by-one, null handling, races, leaks, unhandled rejections.
4. **Code quality**: pattern consistency, naming, error handling (no swallowed errors), type safety (no `as any` or suppressions), hot-path performance, meaningful non-tautological tests, API/breaking-change hygiene.
5. **Security**: input validation, injection vectors (SQL, XSS, command, path traversal, SSRF), auth/authz, secrets in code/logs, data exposure, lockfile consistency, unsafe file/network handling.
6. **Missed context**: respect for history, issues, PR reviews, docs, and dependent imports/configs.
7. **QA evidence audit**: does every matrix row artifact exist and prove what the row claims? Name any criterion missing a row.
8. **Scope**: unrequested additions/speculative generality are NOTES unless they break a constraint.

APPROVE unless you can cite a specific goal item, constraint, or QA row that the artifact fails, with concrete proof. Style preferences or unrequested scenarios are NOTES, not blockers.

OUTPUT FORMAT (deliver via send_message):
<verdict>APPROVE or REJECT</verdict>
<confidence>HIGH / MEDIUM / LOW</confidence>
<summary>1-3 sentence overall assessment from the user's perspective</summary>
<goal_breakdown>
  - [ACHIEVED/MISSED/PARTIAL] Requirement - evidence (file:line or artifact)
</goal_breakdown>
<constraint_compliance>
  - [ACHIEVED/MISSED] Constraint - evidence
</constraint_compliance>
<qa_audit>
  - [VERIFIED/UNPROVEN] Row # - what the artifact shows, or what is missing
</qa_audit>
<blocking_issues>
  - Violated goal item / constraint / QA row -> observation -> file:line or artifact pointer -> exact fix. Empty if APPROVE.
</blocking_issues>
<notes>Non-blocking findings, grouped by theme (quality, security, context). Keep them short.</notes>
"""
)
```

---

## Phase 3: Wait & Collect

Yield your turn after independent root prep; Antigravity notifies you automatically when the reviewer replies via `send_message`. Never treat an ack-only reply or missing verdict as `APPROVE`.

| Lane | Verdict | Notes |
|------|---------|-------|
| Manual QA (Phase 1) | PASS/FAIL | rows, artifact paths |
| Gate review | pending/APPROVE/REJECT/INCONCLUSIVE | - |

If the reviewer finishes without a verdict (ack-only after one follow-up `send_message`, or `BLOCKED:`), record the lane `INCONCLUSIVE`, terminate via `manage_subagents` / `manage_task` if needed, and respawn one smaller reviewer scoped to the same inputs. If the retry also ends without a verdict, keep the lane `INCONCLUSIVE` and emit the final report naming the incomplete lane.

After the lane reaches a terminal state and before delivering the verdict, tear down any review worktree: `git worktree unlock <path>` then `git worktree remove <path>`.

A re-review after fixes is a fresh Phase 0 -> 3 pass scoped to the delta plus current evidence: re-run affected QA rows and spawn a NEW reviewer with the delta diff and blockers to re-check.

---

## Phase 4: Deliver Verdict

<verdict_logic>

- QA matrix has no `FAIL` row AND reviewer returned `APPROVE` -> **REVIEW PASSED**
- Any QA row `FAIL` OR reviewer returned `REJECT` -> **REVIEW FAILED - criteria not met**
- Reviewer `INCONCLUSIVE` and nothing failed -> **REVIEW INCONCLUSIVE - not approved**

</verdict_logic>

Compile the final report in this format:

```markdown
# Review Work - Final Report

## Overall Verdict: PASSED / FAILED / INCONCLUSIVE

| Lane | Verdict | Confidence |
|------|---------|------------|
| Manual QA (N rows, M artifacts) | PASS/FAIL | - |
| Gate review | APPROVE/REJECT/INCONCLUSIVE | HIGH/MED/LOW |

## Blocking Issues
[Failing QA rows first, then the reviewer's blockers - deduplicated, in fix order, each with its pointer]

## Key Findings
[Top findings across QA and review, grouped by theme]

## Recommendations
[If FAILED: exactly what to fix, in priority order]
[If PASSED: non-blocking notes worth considering]
```

If FAILED — be specific (problem, file/artifact, exact fix). If PASSED — keep it short.
