---
name: tech-debt-audit
description: "Thorough, file-cited technical debt audit across 9 dimensions using AST-grep (tree-sitter), grep, language-native tooling, and optionally CodeGraph knowledge graph. Produces TECH_DEBT_AUDIT.md with severity, effort estimates, and prioritized fixes. Use when asked for codebase health check, tech debt audit, architecture review, code quality assessment, or cleanup planning. Triggers: 'tech debt', 'technical debt', 'debt audit', 'code health', 'technical debt audit', 'codebase health check', 'find tech debt', 'debt analysis', 'audit code quality'."
---

# Tech Debt Audit Protocol

Model-agnostic technical debt audit for Antigravity. Uses Antigravity's built-in tools (`run_command` with `rg`/`Select-String`/`sg`, `read_file`, `write_file`, `invoke_subagent`, `send_message`) plus **optional CodeGraph MCP** (`codegraph_explore`) when `.codegraph/` exists. Produces a grounded, citable `TECH_DEBT_AUDIT.md` artifact.

## CodeGraph Enhancement (Optional)

If [CodeGraph](https://github.com/colbymchenry/codegraph) is indexed (`.codegraph/` exists at repo root), its MCP tool (`codegraph_explore`) or CLI (`codegraph explore "<symbol or question>"`) supersedes or augments the standard tool searches in the dimensions marked below. CodeGraph gives you:
- **Symbol search & call graph** — relevant symbols' verbatim source plus call paths (callers/callees), including dynamic-dispatch hops text search cannot follow
- **Impact & architecture boundaries** — entry points, dependencies, and framework-aware routes in one call

Subagents spawned via `invoke_subagent()` should check whether `codegraph_explore` is available or fall back to standard `run_command` (`rg`/`Select-String`/`sg`) + `read_file` searches.

---

## Output

Write results to `TECH_DEBT_AUDIT.md` in the repo root with:

1. **Executive Summary** — 3-5 sentences: overall health, worst dimension, quick wins count
2. **Mental Model** — the repo's architecture in 1 paragraph (what it does, stack, module boundaries)
3. **Findings Table** — columns: ID, Category, File:Line, Severity (Critical/High/Medium/Low), Effort (Hours), Description, Recommendation
4. **Top 5 Priorities** — ranked by impact/effort ratio
5. **Quick Wins Checklist** — items under 30 minutes each
6. **"Looks Bad But Is Fine"** — patterns that look like debt but are intentional
7. **Open Questions** — things the maintainer should clarify

## Phase 0: Orient

### Standard (always run)
1. `run_command` (`Get-ChildItem -Recurse -File` on PowerShell or `rg --files` / `find`) — map the language stack
2. `read_file("package.json")` / `pyproject.toml` / `Cargo.toml` — inspect dependencies and build tooling
3. `run_command("git log --oneline -200")` — churn: find highest-change files
4. `run_command` (line count per file) — find largest files (>300 LOC are candidates)
5. Cross-reference high-churn + large = debt hot zones
6. Write the mental model paragraph in your own working context

### CodeGraph Enhancement (if available)
Instead of guessing module boundaries, query the code graph:

```
codegraph_explore(query="architecture overview and main modules")
```
This returns symbol relationships and source grouped by file. Use the structure as your architectural mental model instead of hand-inferring it from directory names.

```
codegraph_explore(query="main entry points and execution flow")
```
This surfaces entry points and call chains. Use these to understand how the code actually flows vs how the directory layout suggests it flows.

## Phase 1: Audit Across 9 Dimensions

Use `run_command` (`sg`, `rg`, `Select-String`, `git`) and `read_file` for each dimension. Run parallel tool calls within each dimension. Every finding MUST cite `file:line:col`.

### 1. Architectural Decay

#### Standard (always run)
- `run_command("sg -p \"import { $$$ } from '$SRC'\" -l ts .")` — map module graph, look for circular patterns
- `run_command("sg -p \"class $NAME { $$$ }\" -l ts .")` — check for god classes
- `run_command` (`rg -n "TODO|FIXME|HACK|XXX|WORKAROUND|TEMP"` or `Select-String`) — tagged debt markers
- `run_command` (`rg -n "async|await"`) on sync-looking files — misplaced async boundaries
- `run_command` line count on each large file found in Phase 0 (`(Get-Content <file>).Count` in PowerShell or `wc -l <file>`)

#### CodeGraph Enhancement (if available)

**Dead code & circular dependencies:**
```text
codegraph_explore(query="callers of <suspected-dead-function-or-class>")
codegraph_explore(query="module dependencies, upstream callers, and architecture boundaries for <module-or-file>")
```
If `codegraph_explore` shows zero non-test callers for an exported symbol, it is a dead code candidate. If module A depends on B and B depends on A, flag the cycle.

#### What to flag
- Files > 500 LOC (god files)
- Functions > 80 LOC or > 4 nesting levels
- Classes with > 15 methods or > 400 LOC
- Import cycles (A → B → A)
- Dead exports: function/class defined but never imported elsewhere
- Commented-out code blocks (>3 consecutive lines)

### 2. Consistency Rot

#### Standard (always run)
- `run_command("sg -p \"import $CLIENT from '$PKG'\" -l ts .")` — multiple HTTP clients
- `run_command` (`rg -n "console\.log|console\.error|console\.warn"`) — direct console use vs logger
- `run_command("sg -p \"try { $$$ } catch ($$$) { $$$ }\" -l ts .")` — error handling patterns
- `run_command` (`rg -n "as any|@ts-ignore|@ts-expect-error|as unknown"`) — type escapes
- `run_command` (`rg -n "eslint-disable|prettier-ignore"`) — lint suppressions

#### What to flag
- 3+ ways of doing the same thing (HTTP, logging, validation, config)
- Mixed naming conventions (camelCase + snake_case + PascalCase)
- Multiple date/time handling libraries
- Mixed error response shapes across modules

### 3. Type & Contract Debt

#### Standard (always run)
- `run_command("sg -p \"$VALUE as any\" -l ts .")` — runtime type escapes
- `run_command` (`rg -n "@ts-expect-error"`) — suppressed errors
- `run_command` (`rg -n "@ts-ignore"`) — suppressed errors (legacy)
- `run_command("sg -p \"$NAME: any\" -l ts .")` — typed as any
- `run_command("bunx tsc --noEmit")` (or `uv run basedpyright` / project type-checker) — current type errors

#### What to flag
- `any` types on public APIs and exported interfaces
- Untyped function parameters
- Missing schema validation at API/IO boundaries
- Type-checker errors grouped by file

### 4. Test Debt

#### Standard (always run)
- `run_command` (`Get-ChildItem -Recurse -Include *.test.ts` or `rg --files -g "*.test.ts"`) — find all test files
- `run_command("bun test")` (or project test runner) filtered for `fail|skip|todo` — current test health
- Cross-reference Phase 0 high-churn files with test existence

#### What to flag
- Critical-path files with zero tests
- Skipped tests (`test.skip`, `describe.skip`)
- Tests asserting implementation details vs behavior
- Slow tests (>1s each)

### 5. Dependency & Config Debt

#### Standard (always run)
- `run_command("npm audit --omit=dev")` — known CVEs (if `node_modules` present)
- `read_file("package.json")` — check dependency count and stale deps
- `run_command` (`rg -n "\.env|process\.env|Bun\.env"`) — env var usage
- `run_command` (`rg -n "API_KEY|SECRET|PASSWORD|TOKEN"`) in non-config files — hardcoded config

#### CodeGraph Enhancement (if available)

**Blast radius of core dependencies:**
```text
codegraph_explore(query="upstream callers and dependents of <core-utility-function>")
```
Inspect key internal modules (logger, config loader, HTTP client) to see how widely they are used. A widely-depended-on module with poor error handling or type safety is a high-priority refactor target.

#### What to flag
- Outdated major-version deps
- Dependencies that do the same thing (duplicate libraries)
- Referenced env vars not documented in README
- Hardcoded environment-specific values

### 6. Performance & Resource Hygiene

#### Standard (always run)
- `run_command("sg -p \"for ($$$ of $$$) { $$$ await $$$ }\" -l ts .")` — async-in-loop
- `run_command` (`rg -n "await.*map|await.*filter|await.*forEach"`) — sequential async iteration
- `run_command` (`rg -n "Promise\.all|Promise\.allSettled"`) — existing parallel patterns (good signal)
- `run_command` (`rg -n "addEventListener|on\(|subscribe"`) without `removeEventListener|off\(|unsubscribe` nearby — listener hygiene

#### What to flag
- `await` inside `for/of` loops (sequential when parallel possible)
- N+1 query patterns
- Missing cleanup on event listeners, intervals, handles
- Unnecessary serialization/deserialization

### 7. Error Handling & Observability

#### Standard (always run)
- `run_command("sg -p \"catch ($$$) { $$$ }\" -l ts .")` — catch blocks
- `run_command` (`rg -n "catch.*\{\}|catch.*\{\s*\}"`) — empty catch blocks
- `run_command` (`rg -n "console\.error|logger\.error|log\.error"`) — actual error logging
- `run_command("sg -p \"throw new $ERR($$$)\" -l ts .")` — error types used

#### CodeGraph Enhancement (if available)

**Trace error propagation and impact:**
```text
codegraph_explore(query="how errors propagate through <key-error-handler-or-class> and its callers")
```
If errors are caught and swallowed at multiple levels, flag it. Check blast radius of custom error classes across consumers.

#### What to flag
- Empty catch blocks (worst offense)
- Generic `catch (e) { console.error(e) }` without recovery
- Inconsistent error shapes across modules
- Missing structured logging on critical paths
- Errors swallowed in promise chains (`.catch(() => {})`)

### 8. Security Hygiene

#### Standard (always run)
- `run_command` (`rg -n "api[Kk]ey|api_secret|password|secret|token|credential"`) in source files (not config or env)
- `run_command` (`rg -n "SELECT .* FROM|INSERT INTO|UPDATE.*SET|DELETE FROM"`) — SQL construction
- `run_command` (`rg -n "innerHTML|dangerouslySetInnerHTML"`) — XSS vectors
- `run_command` (`rg -n "eval\(|Function\(|setTimeout\(.*string|setInterval\(.*string"`) — code injection

#### What to flag
- Hardcoded secrets in source
- String-concatenated SQL
- `innerHTML` / `dangerouslySetInnerHTML` usage
- `eval()` or string-based `setTimeout`/`setInterval`
- Permissive CORS or auth middleware

### 9. Documentation Drift

#### Standard (always run)
- `read_file("README.md")` — check if claims match reality
- `run_command` (`rg -n "@param|@returns|@throws"`) — docstring coverage
- `run_command` (`rg -n "FIXME|TODO|HACK|XXX|WORKAROUND"`) — fixme density
- Compare README API examples with actual signatures

#### What to flag
- README claiming features that don't exist
- Public functions without any doc comment
- Comments that contradict the code
- Stale architecture decision records (ADRs) if present

## Phase 2: Deeper Dives (Parallel Subagents)

For large codebases (>50k LOC), delegate heavy dimensions to parallel `explore` subagents via `invoke_subagent`:

```text
invoke_subagent(
  TypeName="explore",
  Role="Tech Debt Auditor (Dimensions 1 & 2)",
  Prompt="[CONTEXT] Tech debt audit. [GOAL] Audit dimensions 1 (Architecture) and 2 (Consistency). [REQUEST] Run ast-grep and text searches for dimensions 1-2 from the tech-debt-audit skill. Report every finding with file:line:col and severity (Critical/High/Medium/Low) via send_message."
)
invoke_subagent(
  TypeName="explore",
  Role="Tech Debt Auditor (Dimensions 3 & 7)",
  Prompt="[CONTEXT] Tech debt audit. [GOAL] Audit dimensions 3 (Type debt) and 7 (Error handling). [REQUEST] Run searches for dimensions 3 and 7 from the tech-debt-audit skill. Report every finding with file:line:col and severity via send_message."
)
```

Spawn 2–3 subagents in parallel, end your turn to collect `send_message` results via reactive wakeup, then synthesize. The main agent handles `codegraph_explore` queries itself while subagents run standard searches.

## Phase 3: Synthesize & Deliver

1. Collect all findings from direct tool calls, CodeGraph queries (if available), and sub-agent results
2. Deduplicate — same issue mentioned by multiple dimensions
3. Classify severity:
   - **Critical** — Causes incorrect behavior, data loss, or security vulnerability
   - **High** — Will cause problems in production; blocks maintenance
   - **Medium** — Reduces maintainability; violates conventions
   - **Low** — Cosmetic; should fix when in the area
4. Estimate effort in hours per finding (conservative)
5. Write `TECH_DEBT_AUDIT.md` with all required sections
6. Report summary to the user

## Severity Rubric

```
Critical = actively causing bugs or security holes
High     = will cause problems under normal operation; blocks changes
Medium   = reduces maintainability; inconsistent; violates team conventions
Low      = cosmetic; would be nice to fix when nearby
```

## Quick Checks Before Finishing

- [ ] Every concrete finding has `file:line:col` citation
- [ ] No generic claims without evidence
- [ ] "Looks Bad But Is Fine" section explains at least 2-3 patterns
- [ ] Top 5 priorities ranked by impact/effort
- [ ] Quick wins are things that can be fixed in <30 minutes each
