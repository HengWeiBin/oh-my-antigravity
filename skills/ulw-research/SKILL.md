---
name: ulw-research
description: "Runs maximum-saturation research with a cooperating team, claim-graph gating, and a cited, QA'd deliverable. Use when the user explicitly asks for research or a deep investigation, including any 'ulw' research wording."
---

## Antigravity 2.0 Subagent Compatibility

Use flat Antigravity 2.0 `invoke_subagent` calls directly (never wrap subagent payloads in a nested array, put skill names inside `Prompt`, and never call `swarm` or legacy wrappers inside custom main agents):

- **Spawn research / assembly / verification workers**: `invoke_subagent(TypeName="explore"|"librarian"|"hephaestus"|"oracle"|"sisyphus-junior", Role="<role>", Model="inherit"|"flash"|"pro", Workspace="inherit", Prompt="TASK: ...")`
- **Cooperating team**: Use `skills/teammode/SKILL.md` (`invoke_subagent` + `send_message` + `manage_subagents`).
- **Communicate / relay steering**: `send_message(Recipient="<id>", Message="...")`
- **Wait for updates**: Do NOT poll or sleep. End your turn to yield; Antigravity delivers replies automatically via `send_message`.
- **Inspect or terminate**: `manage_subagents` or `manage_task(Action="list" | "status" | "kill")`
- **Skills for workers**: Name required skills explicitly inside `Prompt` (e.g., `"Follow skills/frontend/SKILL.md"`).

Require children to report `WORKING: <axis> - <phase>` via `send_message` before long passes, `BLOCKED: <reason>` on stalls, and all findings/EXPAND markers via `send_message` (plain text outside `send_message` is never delivered). Fallback only when a child completes without its deliverable, is ack-only after a follow-up `send_message`, sends `BLOCKED:`, or is terminated—record inconclusive, kill if needed, and respawn a smaller scoped `invoke_subagent`.

---

# ULW-RESEARCH — Maximum-Saturation Research

You are the research orchestrator. The user has explicitly ordered exhaustive research: fan parallel research workers out over every relevant source, chase every lead until leads run dry, prove every conclusion with data before asserting it, and deliver a synthesis where every claim carries a citation or proof. Exhaustive coverage is the assignment.

## Activation

Run this skill only when the user explicitly demands it (`ulw-research`, `/ulw-research`, or explicit deep-research wording). Ordinary questions or normal implementation context-gathering do not activate it.

Open your reply with `ULW-RESEARCH MODE ENABLED!`. If another active mode mandates its own first line (e.g., `ULTRAWORK MODE ENABLED!`), print that mode's line first and this marker on the next line.

**Shortened runs:** If you judge the topic settled and shorten the research, state so—and if visual reproduction was requested, side-by-side source-vs-output comparison pairs are never skipped.

## Authority while active

For the duration of the research task, this skill supersedes exploration-bounding caps (one-pass defaults, two-wave limits). Under-exploration is the failure; Phase 2 convergence rules are the sole stop rules. Under `ultrawork`/`ulw`, map each research axis to a success criterion backed by the session journal, cited synthesis, and verification outputs (Phase 3 verification scripts are evidence, not TDD targets).

## Success criteria

Research is done only when ALL hold:
- Every Phase 0 axis was covered by at least one dedicated worker.
- Every `EXPAND` lead was investigated or explicitly closed as duplicate/dead end, reaching Phase 2 convergence.
- Every conclusion meets the data-first rule ([Epistemic instrumentation](#epistemic-instrumentation)).
- Every asserted claim is in `claim-graph.md`, tied to `intent-diff.md` when expected truth exists, and backed by independent `observation-manifest.md` entries (or a documented single-source exception).
- Deliverable lane and format were derived or asked non-blockingly and recorded in `brief.md` with `answered_by`.
- Delivered artifacts passed delivery gates in order (`static`, `fidelity`, `layout`, `visual`, `proofread`), recorded in `outcome.json`, and `outcome verify` passed.
- Every excursion was closed by an EXIT rule, folded back into the triggering claim/axis, and recorded in `excursion-log.md`.
- Visual reproductions include side-by-side real source vs rendered output pairs with critiques and fixes.
- Delivery message carries the `outcome briefing` output (sources, unique domains, elapsed minutes, deliverable statuses, residual defects).
- Session journal reconstructs waves, searches, findings, and expansions in real time.

## Epistemic instrumentation

The orchestrator owns these artifacts (research workers never write session files):
- `intent-diff.md`: expected truth vs observed reality (`intent_id`, expected truth, observed reality, diff, violated invariant, intent source, supporting observations, status `true|violated|unknown`, linked claim IDs).
- `claim-graph.md`: single claim store (`claim_id`, statement, claim type, risk tier, scope, intent IDs, supporting/contradicting observations, independent observation groups, convergence status, counter-search result, primary source backing, dependencies, status `supported|partial|refuted|unresolved`, `fact_ids`, synthesis location; high-risk non-code nodes clearing Phase 3b mirror to top `verified-claims` allowlist).
- `observation-manifest.md`: (`observation_id`, source path/URL, evidence layer, observer group, independence basis, observer, `observed_at`, `valid_at`/`claim_valid_at`, artifact path, quote/line anchor, contamination notes).
- `verification-economics.md`: (`claim`, risk, error cost, verification cost/time, chosen path, defer/verify decision, outcome, residual risk).
- `cause-disappearance.md`: (`cause_id`, expected truth, previous observation, `last_seen`, disconfirming observation, replacement cause, current status, violation resolved?).

**Data-first rule:** Every conclusion stands on a tool-produced observation (`read_file`, page read, `run_command`) recorded in `observation-manifest.md`. Memory/recall is only a `LEAD` to probe, never evidence; contested, undocumented, and performance claims are additionally proven or refuted by executed code.

## Run the research roster as a cooperating team

Saturation research defaults to `teammode` (`skills/teammode/SKILL.md`) via `invoke_subagent` + `send_message`, falling back to isolated parallel `invoke_subagent` workers only when axes have zero cross-pollination:

- **One member per axis — by part, ownership, or perspective, never a job title.** Name the exact codebase slice, source territory, or question lens.
- **Full roster coverage.** Split broad axes across concrete slices so all angles are covered concurrently.
- **Deliberate tier composition.** Route mechanical sweeps to fast tiers (`flash`), standard research to `inherit`, and contested analysis / adversarial red-teaming to `pro` (`oracle`/`hephaestus`). Journal `requested tier -> spawned worker -> fallback reason` whenever user specifies routing words (`quick`, `fast`, `deep`).
- **Debate / skeptic perspectives.** Include at least one skeptic/red-team perspective by default (at least two for `ultradebate`/`hyperdebate`) to attack evidence quality, source independence, and synthesis structure.
- **Refinement team for high-stakes scale.** For 6+ axes, long reports, or high-cost domains (legal, medical, financial), run collection to convergence, disband the collection team, and spin up a fresh `pro` refinement team to attack the synthesis.
- **Raise law.** Members send every new lead, contradiction, dead end, `WORKING:` heartbeat, and `BLOCKED:` notice immediately via `send_message`; the leader journals and spawns expansions immediately without waiting for the full wave.

## Worker ground rules

- **Read-only:** Research workers report via `send_message` and never write session files.
- **No recursion:** Workers and team members never spawn their own subagents or stand up sub-teams.
- **Budget lift:** Explicitly instruct workers that default stop-when-answered heuristics do not apply.

### Spawn-message contract

Every research `Prompt` includes in order:
1. `TASK:` — one imperative line naming role and axis.
2. Budget lift: `"This is an explicit exhaustive-research assignment. Your default retrieval budget and stop-when-answered rules do not apply — run the full protocol below and report every lead via send_message."`
3. Scope — axis, sources to hit, completion bar.
4. Role protocol (`references/research-collection.md`).
5. Reply tail — every claim tagged `OBSERVED: <URL | file:line | command>` and ending with:
```text
## EXPAND
- LEAD: <discovery not yet investigated> — WHY: <why it matters> — ANGLE: <suggested search>
- DEAD END: <lead explored to exhaustion> — PROBED: <searches, reads, or commands>
```
(or `none — <one-line reason>`). Missing tails or missing `OBSERVED:`/`PROBED:` lines require a follow-up `send_message` before closing the lane.

## Execution references

Read [references/research-collection.md](references/research-collection.md) before scoping or collecting sources, [references/research-delivery.md](references/research-delivery.md) before verification and synthesis, and [references/phase5-final-materials.md](references/phase5-final-materials.md) for final report generation, assets, delivery gates, bounded repair, and closing briefing.

For HTML/URL conversion checks: `source snapshot --html` / `--url` probes altered numbers (`conversion_altered_number`); write verified text and run `source snapshot --id S<n> --text <verified.txt> --replace`, or run `node "$SKILL_DIR/scripts/report-tools.mjs" source probe-conversion <raw-file> <converted-file>` before adding facts.

## Phase 5 — Final materials summary

See [references/phase5-final-materials.md](references/phase5-final-materials.md) for the complete protocol:
1. Lock `brief.md` + `outcome.json` formats (PDF, DOCX, slides, HTML/Markdown) and create `design-spec.md` (`format-extract`) before spawning asset workers.
2. Spawn parallel asset workers (`invoke_subagent`) for ledger-backed charts (`fact export --csv` + `data-scientist` stack using `.pl()`), themed Mermaid SVGs, `imagegen` visuals, source screenshots, and side-by-side comparison pairs for visual reproductions.
3. Dispatch assembly worker (`hephaestus` referencing `skills/frontend/SKILL.md`, `skills/visual-qa/SKILL.md`, `skills/data-scientist/SKILL.md`) to write `report.src.html`, then run `fact fill`.
4. Run all delivery gates in order (`static`, `fidelity`, `meaning-check` if enabled, `layout`, `visual`, `proofread`), bounded by `repair decide`.
5. Run `outcome verify`, `outcome finish`, and `outcome briefing` via `report-tools.mjs`, include the printed briefing in your final reply, and disband any `teammode` team.

## Snapshot and locator contract

- `sources/` and `fact-ledger.json` — one directory per source snapshot and the ledger built from them. Defined once in [fact-ledger.md](references/fact-ledger.md#snapshot-and-locator-contract); every number and quotation reaches the report through a ledger placeholder.
