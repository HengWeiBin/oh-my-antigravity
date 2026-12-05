# Phase 5 — Final Materials & Delivery Gates

The promised formats recorded in `brief.md` and `outcome.json` are binding; `pdf` + `docx` is the default pair only when a document was asked for with no format word and no destination:

| Target | How |
|---|---|
| PDF (default) | Author the report as one self-contained HTML file, then print it headless: `chrome --headless --disable-gpu --no-pdf-header-footer --print-to-pdf=<out.pdf> file://<report.html>`. Embed `design-spec.md` fonts as real webfonts (CJK included) instead of trusting system fallbacks. `uv run --with weasyprint python` is the fallback renderer. |
| DOCX (default) | `pandoc <report.md> -o <out.docx>`, adding `--reference-doc=<template.docx>` for house style; `uv run --with python-docx python` when pandoc is unavailable. Charts and Mermaid renders go in as images. |
| Slides / deck | `uv run --with python-pptx python` — one claim per slide, a chart or diagram per claim. |
| Standalone HTML / Markdown | The authored source itself. |

## Verified editions & `design-spec.md`

- **Every reader-facing edition is filled and verified.** Main report, inline edition, LaTeX sections, and slides are filled by `fact fill` from the same placeholder source, and each is verified by `fact verify`; PDF/DOCX render from a verified source. Record delivered editions with `outcome set <format> delivered --path <file> --verified-by <record>` (adding `--rendered-from <source>` for PDF/DOCX). `outcome verify` refuses unverified editions.
- **Write `design-spec.md` before spawning any asset worker.** Extract from a reference with `node "$SKILL_DIR/scripts/report-tools.mjs" format-extract <reference> --out "$SESSION_DIR/design-spec.md"` (`--from-url` for URLs), filling `TODO: ask` from interview answers. Specify template family, palette tokens, body/heading fonts (gothic CJK webfont when needed, `word-break: keep-all` for Korean), responsive breakpoints, figure standard, and lineage mode (`Lineage: inline` or `Lineage: section`). One font family and palette govern prose, charts, Mermaid, and generated visuals alike.
- **Figure standard:** Fixed-size styled container (`object-fit: contain` semantics—never stretched or cropped), title, axis labels, units, and value labels in the report's language.

## Asset workers (parallel `invoke_subagent`, fed `design-spec.md`)

Visuals are the DEFAULT deliverable—a delivered report without figures is incomplete:
- **Charts from ledger data:** Export CSV via `node "$SKILL_DIR/scripts/report-tools.mjs" fact export --csv --out "$SESSION_DIR/assets/<chart>.csv" --session-dir "$SESSION_DIR"`, then plot via `data-scientist` stack (`uv run --with numpy --with polars --with duckdb --with pyarrow --with matplotlib python`—use `.pl()`, never `.df()`). Carry `data-chart-source="assets/<chart>.csv"` and `<g class="ticks" data-tick-step=".." data-tick-min=".." data-tick-max="..">`.
- **Mermaid graphs:** Process, architecture, argument, timeline, evidence-flow themed to `design-spec.md`; render to SVG and verify files exist.
- **Generated visuals (`imagegen`):** Cover + concept illustration per major theme styled to `design-spec.md`.
- **Source screenshots:** Full-page screenshots of top 5–10 sources saved during collection.
- **Visual reproductions:** Extract source reference frames, render output at identical moments, compose side-by-side pairs, critique and repair within budget ([report-visualization.md](report-visualization.md)).
- **Verify asset manifest** before rendering: confirm every referenced asset exists and is non-empty.

## Assembly worker

Dispatch via `invoke_subagent(TypeName="hephaestus", Role="Research report assembly", Model="pro", Workspace="inherit", Prompt="Follow skills/frontend/SKILL.md, skills/visual-qa/SKILL.md, and skills/data-scientist/SKILL.md...")` passing `design-spec.md`. Default structure: executive summary -> key findings by theme -> detailed analysis (short attributed quotes, charts, Mermaid, visuals, SHA permalinks, verification results) -> comparative analysis -> numbered sources with access dates -> methodology appendix -> correction log. Write `report.src.html` with placeholders, then fill with `node "$SKILL_DIR/scripts/report-tools.mjs" fact fill "$SESSION_DIR/report.src.html" --out "$SESSION_DIR/report.html" --session-dir "$SESSION_DIR"` (and `--inline` for inline edition).

## Delivery gates (must PASS in order)

Record each gate with `node "$SKILL_DIR/scripts/report-tools.mjs" outcome gate <static|fidelity|layout|visual|proofread> <pass|fail|not_run> --session-dir "$SESSION_DIR"`:

1. **Static gates:** `node "$SKILL_DIR/scripts/report-tools.mjs" check "$SESSION_DIR/report.html" --design-spec "$SESSION_DIR/design-spec.md" > "$SESSION_DIR/defects.json"` ([report-gates.md](report-gates.md)).
2. **Fidelity gate:** `node "$SKILL_DIR/scripts/report-tools.mjs" fact verify "$SESSION_DIR/report.html" --session-dir "$SESSION_DIR"` -> `$SESSION_DIR/fidelity-defects.json`.
3. **Meaning verifier (when `meaning check` is `on`):** Run `fact pairs` -> `$SESSION_DIR/pairs.json`, then dispatch a cheap reader (`sisyphus-junior`, `Model="flash"`) and strong reader (`oracle`/`hephaestus`, `Model="pro"`) via `invoke_subagent` on `pairs.json` / `pairs-strong.json` (verdict schema: `pair_id`, `verdict: ok|drift`, `drift_kind`, verbatim `fragment` & `source_fragment`, `explanation`), and merge with `fact meaning-check`. Repair confirmed drift or `--dispute`.
4. **Layout gates:** Run `layout-probe --json`, capture `$SESSION_DIR/boxes.json` in headless browser, re-run `check --layout "$SESSION_DIR/boxes.json"`.
5. **Visual QA:** Render PDF/HTML pages to PNG (`visual-qa`) and inspect pixels (`read_file`) for broken figures, clipping, CJK overflow, blank pages, or bad page breaks.
6. **Proofread gate:** Dispatch a `sisyphus-junior` copy-editor via `invoke_subagent` returning `$SESSION_DIR/polish-edits.json` (`[{"before","after","reason"}]`, text-only, no markup changes). Apply with `fact polish-apply`, verify with `fact polish-diff`, `fact verify`, and `fact pairs --changed-since`, then re-run layout + visual QA on `report.polished.html`.

**Bounded repair:** Run `node "$SKILL_DIR/scripts/report-tools.mjs" repair decide --state "$SESSION_DIR/repair-state.json" --defects "$SESSION_DIR/defects.json" --defects "$SESSION_DIR/fidelity-defects.json" --artifact-bytes <bytes> --renders <pages> --session-dir "$SESSION_DIR"`. Obey `repair` / `deliver` / `block` (max 3 attempts / 2-attempt plateau / oscillation / 15 min). Unresolved `untraceable_number`, `value_mismatch`, `unit_mismatch`, `quote_not_verbatim`, `quote_unbound`, `unbound_sentence`, or `chart_value_untraceable` always block delivery until resolved in the ledger, marked `assumed`, or removed.

## Closing briefing (mandatory)

Run:
```text
node "$SKILL_DIR/scripts/report-tools.mjs" outcome verify --session-dir "$SESSION_DIR"
node "$SKILL_DIR/scripts/report-tools.mjs" outcome finish --session-dir "$SESSION_DIR"
node "$SKILL_DIR/scripts/report-tools.mjs" outcome briefing --session-dir "$SESSION_DIR"
```
Include the printed briefing (sources, unique domains, elapsed minutes, deliverable statuses, gate results, residual defects, repair summary, effort counters, and `fact export` coverage line). Disband any active `teammode` team (`manage_subagents` / `archive`) before delivering.
