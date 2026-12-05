---
name: refactor
description: "Guides a refactor, cleanup, or restructure with the right decomposition. Use when the user asks to refactor, simplify, extract, or modernize code."
---

# Intelligent Refactor

Performs deterministic, evidence-backed refactoring with full codebase awareness. Unlike blind search-and-replace, this workflow:

1. **Clarifies intent** before touching code.
2. **Maps the codebase** with parallel `explore` subagents and direct inspection.
3. **Assesses test coverage** and establishes a verification baseline.
4. **Plans atomic steps** (using `prometheus` for non-trivial scopes).
5. **Executes incrementally** with `edit_file`, `write_file`, or `ast-grep`, verifying after every step.
6. **Validates regressions** with the full test, type-check, and lint suite.

## Arguments & Options

Users may invoke `/refactor <target> [--scope=<file|module|project>] [--strategy=<safe|aggressive>]`:

- **target**: File path (`src/auth/handler.ts`), symbol name (`AuthService`), pattern, or goal description.
- **--scope** (default: `module`): `file` | `module` | `project`.
- **--strategy** (default: `safe`): `safe` (conservative, high test coverage required) | `aggressive` (broader structural changes with adequate verification).

---

## Phase 0: Intent Gate (Mandatory First Step)

Classify the request before taking action:

| Signal | Classification | Action |
|--------|----------------|--------|
| Specific file or symbol | Explicit | Proceed to Phase 1 |
| "Refactor X to Y" | Clear transformation | Proceed to Phase 1 |
| "Improve" / "Clean up" | Open-ended | Ask in plain text what specific improvement is desired |
| Ambiguous scope | Uncertain | Ask in plain text which modules or files are in scope |
| Missing outcome | Incomplete | Ask in plain text for the desired end state |

Confirm all four before proceeding:
- Target is clearly identified.
- Desired outcome is understood.
- Scope is defined (`file`, `module`, or `project`).
- Success criteria can be articulated.

If anything is ambiguous, ask the user directly in plain text with your interpretation, the ambiguity, concrete options, and a recommended default.

---

## Phase 1: Codebase Analysis (Parallel Exploration)

### 1.1 Launch Parallel `explore` Subagents

Spawn independent exploration slices concurrently using flat `invoke_subagent` calls (one call per subagent; do not wrap calls in a nested array object):

```python
# 1. Locate target definitions and direct usages
invoke_subagent(
    TypeName="explore",
    Role="target-finder",
    Prompt="Find all occurrences and definitions of <TARGET>. Report exact file paths, line numbers, and usage patterns."
)

# 2. Map reverse dependencies and callers
invoke_subagent(
    TypeName="explore",
    Role="dependency-mapper",
    Prompt="Find all code that imports, calls, or depends on <TARGET>. Report dependency chains and import edges."
)

# 3. Identify established codebase patterns
invoke_subagent(
    TypeName="explore",
    Role="pattern-scout",
    Prompt="Find analogous implementations and conventions around <TARGET>. Report established patterns to preserve."
)

# 4. Locate related test suites
invoke_subagent(
    TypeName="explore",
    Role="test-scout",
    Prompt="Find all test files and fixtures covering <TARGET>. Report test paths, test cases, and coverage gaps."
)
```

For single-file `--scope=file` refactors, you may skip multi-agent fan-out and inspect directly with `read_file` and `run_command`.

### 1.2 Direct Inspection

While or after subagents run, inspect key files directly:

- Use `read_file` on target files and primary callers.
- If `.codegraph/` exists at the repository root, query `codegraph_explore` to trace symbol definitions and call paths.
- Use `run_command` with PowerShell-compatible search or AST tools:

```powershell
# Text search across modules
rg -n "<search_term>" src/
# Or pure PowerShell fallback
Get-ChildItem -Path src -Recurse -File -Include *.py,*.ts | Select-String -Pattern "<search_term>"

# Structural AST search (preview via ast-grep skill helper)
uv run python skills/ast-grep/scripts/ast_grep_helper.py search "function $NAME($$$) { $$$ }" --lang ts src/
```

Wait for all spawned `explore` subagents to report back via `send_message` or completion notifications before moving to Phase 2.

---

## Phase 2: Build Codemap & Constraints

Synthesize Phase 1 findings into a concise codemap:

- **Core files (direct impact)**: exact paths and line ranges.
- **Dependency graph**: what `<TARGET>` imports and what imports/calls `<TARGET>`.
- **Impact zones**: Core (HIGH risk), Consumers (MEDIUM risk), Edge (LOW risk), with test coverage notes.
- **Refactoring constraints**:
  - **MUST follow**: established patterns and conventions.
  - **MUST NOT break**: public APIs and critical call paths.
  - **Safe to change**: isolated internal helpers.
  - **Requires migration**: breaking signature or contract changes.

---

## Phase 3: Test Assessment & Verification Strategy

### 3.1 Detect Test & Check Commands

Inspect project configuration using `read_file` or `run_command` (PowerShell 5.1 syntax):

```powershell
# Inspect available Python, Node, or Go test tooling
Get-ChildItem -File | Where-Object { $_.Name -in @('pyproject.toml','pytest.ini','package.json','tsconfig.json','go.mod') } | Select-Object Name
```

Run the relevant baseline checks via `run_command` (using `;` to chain commands in Windows PowerShell 5.1):

```powershell
# Python example
uv run pytest; if ($LASTEXITCODE -ne 0) { Write-Error "Baseline tests failed" }

# TypeScript / Node example
npm test; npx tsc --noEmit
```

### 3.2 Coverage Gate

| Coverage Level | Verification Strategy |
|----------------|-----------------------|
| HIGH (>80%) | Run existing tests after every step |
| MEDIUM (50-80%) | Run existing tests + add targeted regression assertions |
| LOW (<50%) | Pause and propose adding characterization tests before refactoring |
| NONE | Block aggressive refactoring; ask user in plain text whether to add tests first or abort |

Document the **Verification Plan** (exact test, type-check, and lint commands plus invariants that must hold after every step).

---

## Phase 4: Plan Generation

For small `--scope=file` refactors, list the atomic steps inline. For `--scope=module` or `--scope=project`, delegate plan creation to `prometheus`:

```python
invoke_subagent(
    TypeName="prometheus",
    Role="refactor-planner",
    Prompt="""Create an atomic refactoring plan.
Goal: <user request>
Codemap: <Phase 2 codemap>
Verification Plan: <Phase 3 commands and invariants>
Requirements:
1. Break work into small, independently verifiable steps ordered by dependency.
2. Specify exact file paths, symbols, and rollback notes per step.
3. Classify each step as file-independent (disjoint files) or cross-file dependent.
4. Recommend 'parallel' execution only when >= 3 file-independent steps exist; otherwise 'sequential'."""
)
```

Validate that the returned plan covers all impacted files, respects dependency order, and specifies verification commands per step.

---

## Phase 5: Execute Refactoring

### 5.1 Sequential Path (Default)

For each step in the plan:

1. **Read** the target file(s) with `read_file` to confirm current state.
2. **Apply** the change:
   - For structural rewrites across patterns, preview first with `ast-grep` (`--apply` only after inspecting the preview).
   - For targeted code edits, use `edit_file` (or `write_file` for new extracted modules).
   - If operating as an orchestrator that must not edit code directly, delegate the edit step to `sisyphus-junior` or `hephaestus` via `invoke_subagent`.
3. **Verify** immediately via `run_command` (tests, type-check, linter).
4. **Recover on failure**:
   - Stop immediately; never proceed to the next step with failing checks.
   - Inspect the failure, revert or fix the broken hunk, or consult `oracle` via `invoke_subagent(TypeName="oracle", Role="refactor-advisor", Prompt=...)`.
   - After 3 consecutive verification failures on the same step, stop and report the blocker to the user.

### 5.2 Parallel Worker Path (When `file_independent_steps >= 3`)

When the plan identifies 3 or more disjoint, file-independent steps:

1. Check `manage_task(Action="list")` to ensure no stale background tasks are running.
2. Spawn specialized workers with flat `invoke_subagent` calls (one call per worker):

```python
invoke_subagent(
    TypeName="sisyphus-junior",
    Role="refactor-worker-1",
    Prompt="Execute assigned refactoring steps verbatim on disjoint files. Use read_file, edit_file, and ast-grep as needed. Report changed files and summary via send_message. Do not run full-suite tests until instructed."
)

invoke_subagent(
    TypeName="sisyphus-junior",
    Role="refactor-worker-2",
    Prompt="Execute assigned refactoring steps verbatim on disjoint files. Use read_file, edit_file, and ast-grep as needed. Report changed files and summary via send_message. Do not run full-suite tests until instructed."
)
```

3. Deliver codemap constraints and exact step assignments via `send_message(Recipient="<subagent_id>", Message="...")`.
4. As workers report completion, verify their changes by reading the modified files with `read_file` and running the verification suite via `run_command` (or spawning an independent `oracle` review).
5. On verification failure, send targeted fix instructions via `send_message` or escalate after 3 failed retries.
6. Terminate completed workers with `manage_task(Action="kill", TaskId="<id>")` and confirm clean state with `manage_task(Action="list")` before Phase 6.

### 5.3 Checkpoints

Only create git commits if the user explicitly requested commits or an approved PR workflow requires them; never stage or commit changes unprompted.

---

## Phase 6: Final Verification & Summary

Run the full verification suite via `run_command` after all edits are complete:

```powershell
# Example full verification (adapt to project toolchain)
uv run pytest; uv run ruff check .
```

Ensure all spawned subagents are cleaned up (`manage_task(Action="list")`), read back modified files to confirm clean diffs, and report a concise summary:

- **What changed**: concise list of structural improvements.
- **Files modified**: clickable links with line ranges where helpful.
- **Verification results**: exact commands executed and observed pass/fail outputs.
- **Regressions**: confirm zero regressions or clearly list any remaining warnings.

---

## Guardrails

- **Never** proceed past failing tests or suppress type errors (`as any`, `# type: ignore`, `@ts-ignore`) to force a pass.
- **Never** delete existing tests to make a refactoring pass.
- **Never** rely on deprecated or dropped host tools; ask questions in plain text and use native Antigravity 2.0 tools (`read_file`, `edit_file`, `write_file`, `run_command`, `invoke_subagent`, `send_message`, `manage_task`).
- **Consult `librarian`** via `invoke_subagent` when migrating deprecated third-party APIs so replacements match current official docs.
- **Consult `oracle`** via `invoke_subagent` for complex architectural trade-offs or stubborn regressions.
