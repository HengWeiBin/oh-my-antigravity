---
name: init-deep
description: "Initializes a hierarchical AGENTS.md knowledge base for a project. Use when a repo needs its structure, commands, and conventions documented for agents."
---

# /init-deep

Generate hierarchical `AGENTS.md` files: root plus complexity-scored subdirectories.

## Usage

```text
/init-deep                      # Update mode: modify existing + create new where warranted
/init-deep --create-new         # Read existing -> remove all -> regenerate from scratch
/init-deep --max-depth=2        # Limit directory depth (default: 3)
```

---

## Workflow (High-Level)

1. **Discovery + Analysis** (concurrent)
   - Spawn background `explore` subagents via `invoke_subagent` immediately
   - Main session: `run_command` structural scan + CodeGraph/ast-grep code map + read existing `AGENTS.md` via `read_file`
2. **Score & Decide** — Determine `AGENTS.md` locations from merged findings
3. **Generate** — Root first, then subdirectories in parallel via `invoke_subagent`
4. **Review** — Deduplicate, trim, validate

Track phase progress (`discovery` → `scoring` → `generate` → `review`) in your working checklist.

---

## Phase 1: Discovery + Analysis (Concurrent)

### Spawn Background Explore Subagents Immediately

Don't wait—these run in parallel while the main session analyzes structure. Ground every agent in real symbol data via `ast-grep` (`/ast-grep`) or `codegraph_explore` (when `.codegraph/` exists) instead of guessing from conventions.

```text
invoke_subagent(TypeName="explore", Role="Structure Explorer", Prompt="Project structure: map real directory layout and symbol exports -> REPORT deviations from standard patterns via send_message")
invoke_subagent(TypeName="explore", Role="Entrypoint Explorer", Prompt="Entry points: FIND main files, trace reach and call paths -> REPORT non-standard organization via send_message")
invoke_subagent(TypeName="explore", Role="Convention Explorer", Prompt="Conventions: FIND config files (.eslintrc, pyproject.toml, .editorconfig, oxlint/ruff) -> REPORT project-specific rules via send_message")
invoke_subagent(TypeName="explore", Role="Anti-Pattern Explorer", Prompt="Anti-patterns: FIND 'DO NOT', 'NEVER', 'ALWAYS', 'DEPRECATED' comments -> LIST forbidden patterns via send_message")
invoke_subagent(TypeName="explore", Role="Build & CI Explorer", Prompt="Build/CI: FIND .github/workflows, Makefile, Taskfile -> REPORT non-standard patterns via send_message")
invoke_subagent(TypeName="explore", Role="Test Pattern Explorer", Prompt="Test patterns: FIND test configs/structure and core module coverage -> REPORT unique conventions via send_message")
```

**Dynamic Subagent Scaling**: after structural analysis, spawn additional `explore` subagents for large repos:

| Factor | Threshold | Additional Agents |
|---|---|---|
| **Total files** | >100 | +1 per 100 files |
| **Total lines** | >10k | +1 per 10k lines |
| **Directory depth** | ≥4 | +2 for deep exploration |
| **Large files (>500 lines)** | >10 files | +1 for complexity hotspots |
| **Monorepo** | detected | +1 per package/workspace |
| **Multiple languages** | >1 | +1 per language |

Example dynamic spawns:

```text
invoke_subagent(TypeName="explore", Role="Large File Analyzer", Prompt="Large file analysis: FIND files >500 lines, REPORT complexity hotspots via send_message")
invoke_subagent(TypeName="explore", Role="Deep Module Explorer", Prompt="Deep modules at depth 4+: FIND hidden patterns and internal conventions via send_message")
invoke_subagent(TypeName="explore", Role="Shared Utility Explorer", Prompt="Cross-cutting concerns: FIND shared utilities across directories via send_message")
```

### Main Session: Concurrent Analysis

While subagents run, the main session executes via `run_command` and `read_file`:

#### 1. Structural Analysis (`run_command`)

On Windows PowerShell 5.1:

```powershell
# Files per top-level directory and code concentration
Get-ChildItem -Recurse -File | Where-Object { $_.FullName -notmatch '\\(\.git|node_modules|\.venv|dist|build)\\' } | Group-Object DirectoryName | Sort-Object Count -Descending | Select-Object -First 30 Count, Name

# Existing AGENTS.md / CLAUDE.md
Get-ChildItem -Recurse -File -Include 'AGENTS.md','CLAUDE.md' | Where-Object { $_.FullName -notmatch '\\node_modules\\' } | Select-Object FullName
```

On POSIX shells (`find` + `awk`):

```bash
find . -type f -not -path '*/.*' -not -path '*/node_modules/*' | sed 's|/[^/]*$||' | sort | uniq -c | sort -rn | head -30
find . -type f \( -name "AGENTS.md" -o -name "CLAUDE.md" \) -not -path '*/node_modules/*' 2>/dev/null
```

#### 2. Read Existing `AGENTS.md`

For each existing file found, call `read_file(Path=file)` and extract key insights, conventions, and anti-patterns into an `EXISTING_AGENTS` map.
If `--create-new`: read all existing files first to preserve verified context, then remove and regenerate.

#### 3. Code Map — CodeGraph & `ast-grep`

- If `.codegraph/` exists, call `codegraph_explore` for architecture overview and main entry points.
- Run `ast-grep` (`/ast-grep` -> `scripts/ast_grep_helper.py` or `sg`): export inventory and import dependency edges for the scoring matrix.

### Collect Subagent Results

End your turn when ready to receive subagent completions via reactive wakeup (`send_message`), then merge structural scan + CodeGraph/ast-grep + existing `AGENTS.md` + subagent findings.

---

## Phase 2: Scoring & Location Decision

### Scoring Matrix

| Factor | Weight | High Threshold | Source |
|---|---|---|---|
| File count | 3x | >20 | `run_command` |
| Subdir count | 2x | >5 | `run_command` |
| Code ratio | 2x | >70% | `run_command` |
| Unique patterns | 1x | Has own config | `explore` |
| Module boundary | 2x | Has `index.ts` / `__init__.py` | `run_command` |
| Symbol density | 2x | >30 symbols | CodeGraph / `ast-grep` |
| Export count | 2x | >10 exports | CodeGraph / `ast-grep` |
| Reference centrality | 3x | >20 refs | CodeGraph / `rg` |

### Decision Rules

| Score | Action |
|---|---|
| **Root (.)** | ALWAYS create |
| **>15** | Create `AGENTS.md` |
| **8-15** | Create if distinct domain |
| **<8** | Skip (parent covers) |

---

## Phase 3: Generate `AGENTS.md`

**File Writing Rule**: If `AGENTS.md` already exists at the target path → use `edit_file`. If it does NOT exist → use `write_file`. Always verify existence from Phase 1 discovery or `Test-Path` first.

### Root `AGENTS.md` (Full Treatment)

```markdown
# PROJECT KNOWLEDGE BASE

**Generated:** {TIMESTAMP}
**Commit:** {SHORT_SHA}
**Branch:** {BRANCH}

## OVERVIEW
{1-2 sentences: what + core stack}

## STRUCTURE
```
{root}/
├── {dir}/    # {non-obvious purpose only}
└── {entry}
```

## WHERE TO LOOK
| Task | Location | Notes |
|------|----------|-------|

## CODE MAP
{From CodeGraph/ast-grep - skip only if neither exists or project <10 files}

| Symbol | Type | Location | Refs | Role |
|--------|------|----------|------|------|

## CONVENTIONS
{ONLY deviations from standard}

## ANTI-PATTERNS (THIS PROJECT)
{Explicitly forbidden here}

## UNIQUE STYLES
{Project-specific}

## COMMANDS
```bash
{dev/test/build}
```

## NOTES
{Gotchas}
```

**Quality gates**: 50–150 lines, no generic advice, no obvious info.

### Subdirectory `AGENTS.md` (Parallel)

Launch writing subagents in parallel for each non-root location:

```text
invoke_subagent(
  TypeName="sisyphus-junior",
  Role="AGENTS.md Writer ({loc.path})",
  Prompt="""
Generate AGENTS.md for: {loc.path}
- Reason: {loc.reason}
- 30-80 lines max
- NEVER repeat parent content
- Sections: OVERVIEW (1 line), STRUCTURE (if >5 subdirs), WHERE TO LOOK, CONVENTIONS (if different), ANTI-PATTERNS
- Use edit_file if AGENTS.md exists, write_file otherwise. Report result via send_message.
"""
)
```

End your turn and wait for reactive wakeup notifications until all writing subagents finish.

---

## Phase 4: Review & Deduplicate

For each generated file (read back via `read_file`):
- Remove generic advice
- Remove parent duplicates
- Trim to size limits
- Verify telegraphic style

---

## Final Report

```text
=== init-deep Complete ===

Mode: {update | create-new}

Files:
  [OK] ./AGENTS.md (root, {N} lines)
  [OK] ./src/hooks/AGENTS.md ({N} lines)

Dirs Analyzed: {N}
AGENTS.md Created: {N}
AGENTS.md Updated: {N}

Hierarchy:
  ./AGENTS.md
  └── src/hooks/AGENTS.md
```

---

## Anti-Patterns

- **Static agent count**: MUST scale subagents based on project size/depth
- **Sequential execution**: MUST run `explore` subagents + structural scan + CodeGraph/ast-grep concurrently
- **Ignoring existing**: ALWAYS read existing `AGENTS.md` first, even with `--create-new`
- **Over-documenting**: Not every directory needs `AGENTS.md`
- **Redundancy**: Child never repeats parent
- **Generic content**: Remove anything that applies to ALL projects
- **Verbose style**: Telegraphic or die
