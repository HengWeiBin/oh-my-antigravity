---
name: security-research
description: "Evidence-based parallel security audit skill. Orchestrates 3 vulnerability hunters and 2 PoC verification engineers via native invoke_subagent to identify attack paths, prove exploitability safely, classify CWE root causes, and calibrate severity. Triggers: 'security-research', 'security research', 'security review', 'vulnerability audit', 'exploitability audit'."
---

# Security Research — Parallel Vulnerability Audit

Run an evidence-based, exploitability-driven security audit using 5 cooperating subagents: **3 Vulnerability Hunters** and **2 PoC/Verification Engineers**. Every surviving finding must be backed by concrete code evidence, an attacker capability, a reachable path, and either a minimal safe PoC or a rigorous static proof.

## Preconditions & Target Resolution

Before spawning subagents:

1. Confirm you are running in the orchestrator/main session with `invoke_subagent` available.
2. Identify the concrete audit target: repository, git diff range, PR, release candidate, directory list, or threat surface.
3. If no target was specified, default to the current branch diff against its upstream/merge base; if the working tree has no diff, audit security-sensitive entry points across the repository.
4. If scope or constraints (such as offline-only or read-only checks) remain ambiguous, ask the user directly in plain text before launching workers—never invoke deprecated or unavailable host tools.

## Severity & Evidence Rules

Use CWE for root-cause classification, OWASP WSTG/ASVS for control verification, and CVSS v4.0 concepts for exploitability/impact reasoning:

- **No severity without an attack path.** Reject generic hardening advice unless linked to a concrete reachable weakness.
- **No Critical or High rating** without explicit exploit preconditions, attacker-controlled input, and demonstrated impact.
- **Keep CWE distinct from severity.** A CWE describes the bug class; exploitability and blast radius determine severity.
- **Safety first.** Never run destructive payloads or test against external/production systems. Use local fixtures, dry runs, unit-test harnesses, or static data-flow proofs.

---

## Audit Team Architecture

Spawn all subagents using **flat** `invoke_subagent(TypeName=..., Role=..., Prompt=...)` calls (one call per subagent; never pass a batched subagent array object). Coordinate findings via `send_message` and persist intermediate candidate/PoC artifacts under `.scratch/security-research/` when the finding set is large.

| Role | `TypeName` | Focus |
|------|------------|-------|
| `auth-access-hunter` | `oracle` | Authentication, authorization, access control, session/token handling, tenant isolation, confused-deputy flaws |
| `injection-validation-hunter` | `oracle` | Injection (SQL, command, template, XSS), SSRF, path traversal, unsafe deserialization, input validation & sink reachability |
| `secrets-supply-hunter` | `explore` | Hardcoded secrets, credential/env exposure, filesystem/subprocess/archive handling, hook/MCP/config boundaries, dependency & supply-chain surface |
| `poc-verifier-a` | `sisyphus-junior` | Build minimal, safe local PoCs or test harnesses for top candidate findings to prove exploitability |
| `poc-verifier-b` | `sisyphus-junior` | Independently reproduce, falsify, or test control bypasses; downgrade or reject candidates without a working path |

---

## Workflow

### Phase 0: Scope & Baseline Collection

Collect baseline context before assigning hunters (use PowerShell 5.1 syntax with `;` separators and quoted `@` refs):

```powershell
# Inspect branch diff or working tree changes
git status --short; git diff --stat '@{upstream}..HEAD'

# Quick scan for sensitive surfaces (subprocesses, dynamic eval, secrets patterns)
Get-ChildItem -Path src,scripts -Recurse -File -ErrorAction SilentlyContinue | Select-String -Pattern 'subprocess|eval\(|exec\(|shell=True|token|secret|password'
```

If `.codegraph/` exists at the workspace root, use `codegraph_explore` to map entry points and trust-boundary call paths. Also note existing test commands (e.g. `uv run pytest`, `npm test`) and any user constraints.

Ensure `.scratch/security-research/` is clean or initialized if you plan to store handoff files there rather than passing all payloads exclusively via `send_message`.

### Phase 1: Parallel Hunter Pass (3 Vulnerability Hunters)

Launch all 3 hunters concurrently with flat `invoke_subagent` calls:

```python
invoke_subagent(
    TypeName="oracle",
    Role="auth-access-hunter",
    Prompt="""Audit <TARGET_SUMMARY> for authentication, authorization, access-control, session/token, tenant-isolation, and confused-deputy vulnerabilities.
Context: <DIFF_OR_FILE_LIST_AND_CONSTRAINTS>
For each candidate finding report:
1. Title & CWE candidate
2. Exact file path, line numbers, and symbol/function
3. Attacker capability & preconditions
4. Step-by-step attack path (source -> boundary -> impact)
5. Safe verification idea
Reject speculative or generic advice. Send findings via send_message (or write to .scratch/security-research/hunter-auth.md and notify via send_message)."""
)

invoke_subagent(
    TypeName="oracle",
    Role="injection-validation-hunter",
    Prompt="""Audit <TARGET_SUMMARY> for injection (SQL, command, template, XSS), SSRF, path traversal, deserialization, and untrusted input validation gaps.
Context: <DIFF_OR_FILE_LIST_AND_CONSTRAINTS>
For each candidate finding report:
1. Title & CWE candidate
2. Exact file path, line numbers, and source-to-sink trace
3. Attacker-controlled input & preconditions
4. Impact & safe verification idea
Reject speculative or unreachable patterns. Send findings via send_message (or write to .scratch/security-research/hunter-injection.md and notify via send_message)."""
)

invoke_subagent(
    TypeName="explore",
    Role="secrets-supply-hunter",
    Prompt="""Audit <TARGET_SUMMARY> for secret/credential/env exposure, unsafe filesystem/subprocess/archive operations, hook/MCP/config permission boundaries, and dependency/supply-chain risks.
Context: <DIFF_OR_FILE_LIST_AND_CONSTRAINTS>
Return exact file paths, line numbers, config keys, and concrete risk paths. Send findings via send_message (or write to .scratch/security-research/hunter-secrets.md and notify via send_message)."""
)
```

Wait for all 3 hunters to complete. Deduplicate overlapping candidates and filter out any item lacking a plausible attacker-to-impact path.

### Phase 2: Parallel PoC & Falsification Pass (2 Verification Engineers)

Spawn both PoC/Verification Engineers concurrently via flat `invoke_subagent` calls, giving them the deduplicated candidate list (or `.scratch/security-research/candidates.md`):

```python
invoke_subagent(
    TypeName="sisyphus-junior",
    Role="poc-verifier-a",
    Prompt="""Independently verify exploitability for the candidate findings provided below (or in .scratch/security-research/candidates.md).
Rules:
- Build minimal, local-only, non-destructive PoCs or unit-test reproductions (place temporary harnesses only under .scratch/security-research/ and clean up or clearly isolate them).
- Never mutate production configs, external services, or unrelated repo files.
- If live execution is unsafe, construct a dry-run fixture or static data-flow proof.
For each candidate return: status (REPRODUCED | FALSIFIED | STATIC_PROOF), exact command/fixture, observed output, and calibrated severity."""
)

invoke_subagent(
    TypeName="sisyphus-junior",
    Role="poc-verifier-b",
    Prompt="""Act as an adversarial falsifier for the candidate findings provided below (or in .scratch/security-research/candidates.md).
Rules:
- Attempt to disprove each candidate by checking upstream sanitizers, framework defaults, auth middleware, permission checks, and reachability constraints.
- For surviving findings, validate minimal remediation and propose a concrete regression test.
For each candidate return: verdict (CONFIRMED | DOWNGRADE | REJECTED), rationale with exact file/line citations, minimal fix, and regression check."""
)
```

Use `send_message` to relay late updates or cross-check questions between `poc-verifier-a` and `poc-verifier-b` if their conclusions conflict, and `manage_task(Action="status", TaskId=...)` only if inspection is needed.

### Phase 3: Cross-Check, Cleanup & Final Synthesis

1. Reconcile `poc-verifier-a` and `poc-verifier-b` verdicts. Any finding without reproduction or static proof is downgraded to informational/rejected.
2. Clean up all subagents via `manage_task(Action="kill", TaskId="<id>")` and confirm zero active tasks remain via `manage_task(Action="list")`.
3. Clean up any temporary PoC scripts under `.scratch/security-research/` if not needed for user inspection, or clearly note their location.
4. Read modified/referenced source lines directly with `read_file` to verify every citation in the final report.

---

## Final Report Format

```markdown
## Security Research Result

### Verdict
PASS | PASS WITH FINDINGS | BLOCK

### Scope
- Target: <repo / diff / paths>
- Checks run: <exact commands and tools>

### Findings
| Severity | Title | CWE | Exploitability | Impact | Verification | Minimal Fix |
|----------|-------|-----|----------------|--------|--------------|-------------|

### Finding Details
For each surviving finding:
- **Evidence**: `<file_path>:<lines>` and symbol
- **Attack path**: attacker capability -> entry point -> sink/impact
- **Verification / PoC**: exact local command, fixture, or static proof + observed output
- **Severity rationale**: preconditions and blast radius
- **Minimal fix**: smallest targeted code or config change
- **Regression check**: test case to prevent recurrence

### Downgraded or Rejected Candidates
| Candidate | Reason |
|-----------|--------|

### Residual Risk
- Surfaces not tested (e.g., external runtime services, live credentials, unexecuted paths) and why.
```

## Output Rules

- Lead with the **Verdict**; never bury `BLOCK` findings.
- Never report unverified speculation as a confirmed vulnerability.
- Never claim exact CVSS numeric scores unless all vector metrics were explicitly evaluated.
- Every surviving finding must cite verified file paths, line numbers, and observed verification output.
- If zero findings survive verification, state `PASS` plainly and document residual risk.
