![Oh-My-Antigravity](assets/banner.svg)

<div align="center">

[English](README.md) | [繁體中文](README.zh-TW.md)

[![Antigravity](https://img.shields.io/badge/Antigravity-2.38.0%2B-blue?logo=google&style=flat-square)](https://github.com/HengWeiBin/oh-my-antigravity)
[![Python](https://img.shields.io/badge/Python-3.13%2B-blue?logo=python&logoColor=white&style=flat-square)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg?style=flat-square)](LICENSE)
[![Tests](https://img.shields.io/badge/Tests-Passing-brightgreen?style=flat-square)](https://github.com/HengWeiBin/oh-my-antigravity/actions)
[![Release](https://img.shields.io/badge/Release-v0.8.0-orange?style=flat-square)](https://github.com/HengWeiBin/oh-my-antigravity/releases)

</div>

---

## Overview

**Oh-My-Antigravity** is the premier multi-agent orchestration harness engineered specifically for **Google Antigravity 2.0**.

Ported and redesigned from [`code-yeongyu/oh-my-openagent`](https://github.com/code-yeongyu/oh-my-openagent), `oh-my-antigravity` transforms Antigravity into a coordinated software engineering team. It features a unified, zero-overhead Python lifecycle hook engine, strict role-based permission boundaries, and 11 specialized agent personas equipped with 36 turnkey domain skills.

### Key Pillars

- **Conductor Mindset**: Main orchestrators (`sisyphus`, `atlas`, `prometheus`) direct architecture, maintain plans, and delegate tasks without polluting source code directly.
- **Strict Role Permissions**: High-level orchestrators are blocked from mutating source code directly, while worker agents (`hephaestus`, `sisyphus-junior`) are prohibited from tampering with configuration manifests or rules.
- **Zero-Overhead Hook Pipeline**: Built entirely on standard Python 3.13 libraries, hooks run synchronously with sub-millisecond overhead and zero runtime pip dependencies.
- **4-Phase Verification Protocol**: Guarantees that code implementations are never marked finished until files are inspected, tests pass, QA verification is conducted, and exit gates are satisfied.

---

## Quickstart & Installation

Choose one of three installation methods depending on your environment.

### Method 1: Official Antigravity CLI (Recommended)

Install directly through the Antigravity plugin manager:

```bash
agy plugin install https://github.com/HengWeiBin/oh-my-antigravity.git
```

Verify installation:

```bash
agy plugin list
```

---

### Method 2: One-Line Automated Installer

Run the automated installer script to verify prerequisites, install dependencies, and configure the plugin path automatically.

#### macOS & Linux

```bash
curl -fsSL https://raw.githubusercontent.com/HengWeiBin/oh-my-antigravity/main/install.sh | bash
```

#### Windows (PowerShell)

```powershell
irm https://raw.githubusercontent.com/HengWeiBin/oh-my-antigravity/main/install.ps1 | iex
```

Both installers automatically verify that **Python 3.13+** and **Git** are present before completing the setup.

---

### Method 3: Manual Installation (Git Clone)

#### Global Installation (User Configuration)

Deploy user-wide across all Antigravity workspaces:

```bash
# macOS / Linux
git clone https://github.com/HengWeiBin/oh-my-antigravity.git ~/.gemini/config/plugins/oh-my-antigravity

# Windows (PowerShell)
git clone https://github.com/HengWeiBin/oh-my-antigravity.git "$HOME\.gemini\config\plugins\oh-my-antigravity"
```

#### Workspace-Local Installation

Deploy isolated to a single project workspace:

```bash
git clone https://github.com/HengWeiBin/oh-my-antigravity.git <workspace>/.agents/plugins/oh-my-antigravity
```

---

## Architecture & Hook Engine

Antigravity invokes `oh-my-antigravity` through a multi-phase interceptor pipeline configured in [`hooks.json`](hooks.json). Every hook is an isolated Python script reading JSON payloads from `stdin` and emitting validated directives to `stdout`.

### Lifecycle Phases

1. **SessionStart (`scripts/session_start.py`)**:
   - Executes once per conversation session upon initialization.
   - Evaluates workspace capabilities and recommends optimal tools (such as `codegraph_explore` when `.codegraph` and CodeGraph MCP are active).
2. **PreInvocation (`scripts/pre_invocation.py`)**:
   - Executes at the beginning of each user turn.
   - Enforces todo/plan continuation, agent reminders, keyword triggers, and dynamically mounts requested skills matching slash-command syntax. (`AGENTS.md` and behavioral rules are loaded natively by Antigravity).
3. **PreToolUse (`scripts/pre_tool_use.py`)**:
   - Intercepts mutating tool operations (`write_file`, `edit_file`, `run_command`, with legacy aliases still guarded in policy).
   - Enforces role-based permissions: orchestrators cannot edit source code directly; workers cannot modify plugin manifests or task states.
4. **PostToolUse (`scripts/post_tool_use.py`)**:
   - Fires upon completion of subagent invocations or file operations (`invoke_subagent`, `write_file`, `edit_file`, `read_file`).
   - Enforces the 4-Phase Verification Protocol, checks plan format compliance, validates source code comments via comment checker, and alerts on empty responses.
5. **Stop (`scripts/stop.py`)**:
   - Runs during session shutdown or task conclusion to clean scratch files, log session metrics, and enforce plan continuation.

### Hook Interception Lifecycle

```mermaid
flowchart TD
    SessInit([Session Start]) --> SessStart[SessionStart Hook]
    SessStart --> DetectEnv[Probe CodeGraph & Session Context]
    DetectEnv --> User([User Prompt / Turn])
    
    User --> PreInv[PreInvocation Hook]
    
    subgraph PreInvPhase [Phase 1: PreInvocation Dynamic Context]
        PreInv --> SkillMount[Detect Slash Triggers & Auto-load Skills]
        SkillMount --> PlanCont[Enforce Todo / Plan Continuation]
        PlanCont --> UsageRemind[Agent Usage & Inactivity Reminders]
    end
    
    UsageRemind --> AgentDecision{Agent Selects Action}
    
    AgentDecision -->|Calls Tool| PreTool[PreToolUse Hook]
    
    subgraph PreToolPhase [Phase 2: PreToolUse Security Gate]
        PreTool --> RoleCheck{Role Permission Check}
        RoleCheck -->|Orchestrator editing source| DenyTool[Block: Delegate to Worker]
        RoleCheck -->|Worker tampering configs| DenyConfig[Block: Config Protection]
        RoleCheck -->|Permitted Action| ExecTool[Execute Native Tool]
    end
    
    DenyTool --> AgentDecision
    DenyConfig --> AgentDecision
    
    ExecTool --> PostTool[PostToolUse Hook]
    
    subgraph PostToolPhase [Phase 3: PostToolUse Validation]
        PostTool --> VerifyCheck[4-Phase Verification Protocol]
        VerifyCheck --> CommentCheck[Comment & Docstring Checker]
        CommentCheck --> EmptyCheck[Empty Response & Drift Detection]
    end
    
    EmptyCheck --> NextAction{Task Complete?}
    NextAction -->|Iterate / Delegate| AgentDecision
    NextAction -->|All Goals Met| StopHook[Stop Hook / Session Finalize]
    StopHook --> FinalResponse([Deliver Verified Result])
```

### Orchestrator-Worker Delegation Model

```mermaid
sequenceDiagram
    autonumber
    actor User as Developer / User
    participant Orch as Orchestrator (Sisyphus / Atlas)
    participant Spec as Specialist (Explore / Librarian)
    participant Worker as Worker (Hephaestus / Sisyphus-Jr)
    participant Hooks as Lifecycle Hooks Engine

    User->>Orch: Submit Goal / Issue Request
    Hooks-->>Orch: PreInvocation (Inject Context, Rules, & Plan State)
    
    rect rgb(240, 248, 255)
        note over Orch,Spec: Phase A: Discovery & Research
        Orch->>Spec: invoke_subagent(Explore / Librarian)
        Spec-->>Orch: Return Symbols, File Paths, and Documentation
    end

    rect rgb(255, 250, 240)
        note over Orch: Phase B: Plan Formulation
        Orch->>Orch: Construct Structured Todo / Plan Tasks
    end

    rect rgb(245, 255, 245)
        note over Orch,Worker: Phase C: Delegation & Implementation
        Orch->>Worker: invoke_subagent(Hephaestus: Implement Task 1)
        Worker->>Hooks: PreToolUse (write_file / edit_file)
        Hooks-->>Worker: Gate Passed (Worker Role Permitted)
        Worker->>Hooks: PreToolUse (run_command: tests & linters)
        Hooks-->>Worker: Gate Passed
        Worker-->>Orch: Task 1 Completed with Diff & Test Evidence
    end

    rect rgb(255, 240, 245)
        note over Orch: Phase D: Verification Gate
        Hooks-->>Orch: PostToolUse (Verify Diff & Evidence Protocol)
        Orch->>Orch: Phase 1-4 Verification (Confirm Tests Pass)
    end

    Orch->>User: Deliver Production-Ready Result & Changelog
```

---

## Agent Roster

`oh-my-antigravity` bundles 11 specialized agent personas, organized into three distinct tiers: Orchestrators, Workers, and Research Specialists.

| Agent | Type / Role | Model Tier | Description | Permitted Tools Scope |
|---|---|---|---|---|
| **`sisyphus`** | Lead Orchestrator | `inherit` | Primary workflow coordinator. Plans, breaks down epics, delegates tasks to workers, and tracks completion. Blocked from editing source code. | `read_file`, `search_web`, `run_command`, `invoke_subagent`, `manage_task`, `define_subagent`, `manage_subagents`, `send_message`, `.md` / `.omo/` writes (`write_file`, `edit_file`). |
| **`atlas`** | Master Orchestrator | `inherit` | Relentless execution driver. Tracks multi-item todo lists and work plans, continuously delegating until all checklist tasks are 100% finished. | `read_file`, `search_web`, `run_command`, `invoke_subagent`, `manage_task`, `define_subagent`, `manage_subagents`, `send_message`, `.md` / `.omo/` plan updates (`write_file`, `edit_file`). |
| **`prometheus`** | Strategic Planner | `inherit` | Strategic planning consultant. Investigates conventions, gathers codebase facts, and synthesizes complete, decision-complete work plans. | `read_file`, `search_web`, `run_command`, `manage_task`, `.md` / `.omo/` plan documentation (`write_file`, `edit_file`). |
| **`metis`** | Pre-Planning Consultant | `inherit` | Pre-planning analyst. Scrutinizes requirements before planning starts to prevent over-engineering, scope creep, and ambiguous specifications. | Read-only inspection tools (`read_file`, `search_web`). |
| **`momus`** | Plan Reviewer | `inherit` | Hostile plan auditor. Ruthlessly challenges assumptions, spots missing files, identifies unexecutable steps, and exposes blind spots. | Read-only inspection tools (`read_file`, `search_web`). |
| **`hephaestus`** | Deep Worker | `inherit` | Senior staff autonomous engineer. Handles complex, multi-step implementations, architectural refactors, and test suites end-to-end. | Full worker access: `read_file`, `write_file`, `edit_file`, `run_command`, `search_web`, `invoke_subagent`, `manage_task`, `define_subagent`, `manage_subagents`, `send_message`. Config-protected. |
| **`sisyphus-junior`** | Task Executor | `flash` | Fast, disciplined executor focused on bite-sized implementations, bug fixes, and surgical edits with strict adherence to instructions. | Full worker access: `read_file`, `write_file`, `edit_file`, `run_command`, `search_web`, `invoke_subagent`, `manage_task`, `define_subagent`, `manage_subagents`, `send_message`. Config-protected. |
| **`explore`** | Contextual Search | `flash` | Lightning-fast codebase researcher. Locates symbol definitions, implementation files, and usages without modifying files. | Read-only exploration (`read_file`, `run_command`, `search_web`). |
| **`librarian`** | Docs & OSS Specialist | `flash` | External research specialist. Fetches official documentation, external package references, and open-source implementation patterns. | Read-only web and local inspection (`read_file`, `run_command`, `search_web`). |
| **`oracle`** | Architecture Advisor | `inherit` | Strategic technical advisor. Provides deep reasoning for architectural trade-offs, deadlock resolution, security postures, and system debugging. | Read-only analytical tools (`read_file`, `search_web`). |
| **`multimodal-looker`**| Media Analyst | `flash` | Visual inspector for UI screenshots, architecture diagrams, PDF documentation, and visual regression artifacts. | Read-only media & file inspection (`read_file`). |

---

## Bundled Skills Catalog

`oh-my-antigravity` includes **36 production skills**. Any skill can be auto-loaded into an agent turn using slash-command syntax (e.g., `/debugging` or `/programming`).

### 1. Planning & Strategy

| Command | Skill | Description |
|---|---|---|
| `/hyperplan` | `hyperplan` | Hostile multi-agent planning orchestrating 5 competing perspectives for battle-tested blueprints. |
| `/ulw-plan` | `ulw-plan` | Explore-first planning engine (Prometheus) producing decision-complete execution plans before coding. |
| `/ulw-execute` | `ulw-execute` | Boulder-driven plan execution orchestrating parallel worker subagents (supports `--light` profile for streamlined end-of-plan verification). |
| `/teammode` | `teammode` | Orchestrates parallel cooperating subagent workers for concurrent workflow execution. |
| `/ultrawork` | `ultrawork` | Binding ultrawork mode enforcing parallel execution, proactive debugging, and 100% completion. |
| `/ulw-loop` | `ulw-loop` | Systematic evidence-bound task iteration loop breaking goals into atomic verification steps. |

### 2. Engineering & Modernization

| Command | Skill | Description |
|---|---|---|
| `/programming` | `programming` | Modern strict typing (.py, .rs, .ts, .go), parse-don't-validate, zero unwrap/panic, 250 LOC ceiling. |
| `/frontend` | `frontend` | Production UI/UX design, modern CSS/React architecture, animations, and typography excellence. |
| `/refactor` | `refactor` | Guides refactoring, cleanup, or restructuring with clear intent gating, parallel codebase mapping, test baselines, and incremental decomposition. |
| `/remove-ai-slops` | `remove-ai-slops` | Purges repetitive AI code smells, verbose boilerplate, and oversized modules locked by tests. |
| `/remove-deadcode` | `remove-deadcode` | Safely detects and purges unused code backed by LSP validation and atomic commits. |
| `/ast-grep` | `ast-grep` | AST-aware structural search and deterministic codemods across 25 programming languages. |
| `/data-scientist` | `data-scientist` | High-throughput exploratory data analysis, tabular profiling, and DuckDB/Polars analytics. |
| `/visualize` | `visualize` | Autonomous interactive HTML data visualization, charts, and standalone dashboards. |

### 3. Verification, QA & Research

| Command | Skill | Description |
|---|---|---|
| `/eval-integrity` | `eval-integrity` | High-rigor benchmark and LLM-as-a-judge evaluation integrity auditing against contamination. |
| `/visual-qa` | `visual-qa` | Visual verification across responsive screen widths, pixel diffs, and terminal UI layouts. |
| `/review-work` | `review-work` | Post-implementation gate review: hands-on manual QA on the real surface plus ONE gate reviewer auditing goal, constraints, quality, security, and QA evidence. |
| `/debugging` | `debugging` | Hypothesis-driven debugging loop forming ≥3 orthogonal hypotheses with failing regression tests. |
| `/ulw-research` | `ulw-research` | Maximum-saturation research swarm orchestrating parallel explore and librarian agents with claim-graph gating. |

### 4. Browser Automation

| Command | Skill | Description |
|---|---|---|
| `/ultimate-browsing` | `ultimate-browsing` | Stealth browser automation with WAF/bot bypass, platform-native readers, and archive retrieval. |

### 5. Git, GitHub & Triage

| Command | Skill | Description |
|---|---|---|
| `/git` | `git` | Local git workflows: atomic commits, worktrees, base sync, interactive rebasing, squashing, and history search (`blame`, `bisect`, `reflog`). |
| `/github` | `github` | GitHub operations via `gh` CLI and bundled typed Bun CLI: PRs, review threads, CI checks, issues, Actions runs, releases, and branch rulesets. |
| `/github-triage` | `github-triage` | Read-only triage for GitHub issues and PRs with evidence-backed Markdown reports. |
| `/work-with-pr` | `work-with-pr` | End-to-end PR workflow inside isolated task worktrees with CI gates, review loop, and automatic merging. |
| `/get-unpublished-changes` | `get-unpublished-changes` | Computes diffs between HEAD and published package registry versions. |

### 6. Antigravity System Tools & Extended Specialists

| Command | Skill | Description |
|---|---|---|
| `/antigravity-hooks` | `antigravity-hooks` | Guide and best practices for creating, configuring, and testing Antigravity hooks. |
| `/antigravity-subagents`| `antigravity-subagents`| Blueprint for subagent definitions, YAML frontmatter, tool whitelists, and lifecycle states. |
| `/lsp-setup` | `lsp-setup` | Language server configuration and installation across 20+ language environments. |
| `/init` | `init` | Bootstraps project root `AGENTS.md` instruction indexes for AI engineering teams. |
| `/init-deep` | `init-deep` | Generates hierarchical multi-level `AGENTS.md` architecture guides. |
| `/call-atlas` | `call-atlas` | Direct invocation trigger routing execution tasks directly to Atlas orchestrator. |
| `/call-prometheus` | `call-prometheus` | Direct invocation trigger routing architectural planning to Prometheus. |
| `/coding-agent-sessions`| `coding-agent-sessions`| Searches and reconstructs past agent transcripts, session IDs, and context logs. |
| `/security-research` | `security-research` | Evidence-based parallel security audit orchestrating 3 vulnerability hunters and 2 PoC verification engineers to prove exploitability and classify CWE root causes. |
| `/tech-debt-audit` | `tech-debt-audit` | 9-dimensional technical debt assessment producing prioritized remediation ledgers. |
| `/omomomo` | `omomomo` | Easter egg module celebrating oh-my-opencode roots and architecture history. |

---

## Configuration & Customization

### Plugin Manifest (`plugin.json`)

The plugin manifest declares metadata loaded by Antigravity:

```json
{
  "name": "oh-my-antigravity",
  "version": "0.8.0",
  "description": "The ultimate agent orchestration harness for Google Antigravity 2.0, ported from oh-my-openagent.",
  "logo": "assets/logo.svg"
}
```

- **`name`**: Unique plugin identifier.
- **`version`**: Semantic versioning of the installed package.
- **`description`**: Summary displayed in Antigravity plugin listings.
- **`logo`**: Path to the vector brand emblem (`assets/logo.svg`).

### Lifecycle Routing (`hooks.json`)

Configures which lifecycle events and tool matchers trigger interceptor scripts:

```json
{
  "oh-my-antigravity": {
    "SessionStart": [
      {
        "type": "command",
        "command": "uv run python ./scripts/session_start.py",
        "timeout": 5
      }
    ],
    "PreInvocation": [
      {
        "type": "command",
        "command": "uv run python ./scripts/pre_invocation.py",
        "timeout": 8
      }
    ],
    "PreToolUse": [
      {
        "matcher": "^(write_file|edit_file|run_command)$",
        "hooks": [
          {
            "type": "command",
            "command": "uv run python ./scripts/pre_tool_use.py",
            "timeout": 5
          }
        ]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "^(invoke_subagent|write_file|edit_file|read_file)$",
        "hooks": [
          {
            "type": "command",
            "command": "uv run python ./scripts/post_tool_use.py",
            "timeout": 5
          }
        ]
      }
    ],
    "Stop": [
      {
        "type": "command",
        "command": "uv run python ./scripts/stop.py",
        "timeout": 5
      }
    ]
  }
}
```

---

## Contributing

We welcome contributions from the community! Check out our comprehensive [`CONTRIBUTING.md`](CONTRIBUTING.md) guide for details on:

- Setting up the local environment with `uv` and Python 3.13.
- Running test suites: `uv run pytest scripts/tests/`
- Running linters and formatters: `uv run ruff check scripts/`
- Authoring custom subagents and defining YAML frontmatter.
- Creating modular skills and adhering to standard library runtime constraints.

---

## Acknowledgments & Credits

`oh-my-antigravity` is derived and ported from the outstanding work on [`oh-my-openagent`](https://github.com/code-yeongyu/oh-my-openagent) created by [@code-yeongyu](https://github.com/code-yeongyu). We express our sincere gratitude to code-yeongyu and the open-source community for pioneering multi-agent orchestration patterns and developer workflows.

---

## License

This project is licensed under the [MIT License](LICENSE).
Portions derived from `oh-my-openagent`, Copyright (c) 2024–2026 code-yeongyu.
