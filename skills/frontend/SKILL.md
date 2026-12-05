---
name: frontend
description: "Builds, styles, and polishes anything drawn with HTML, CSS, or SVG: web UI, pages, components, HTML reports rendered to PDF or print, figures, PNG/SVG diagrams, slides, and images for Notion or Slack. Use for any styling, layout, animation, or visual-quality task, or when asked to make something look or feel a certain way."
---

# Frontend

This file is a router over `references/`; the rules live there. The flow is `ground -> brief -> build -> subtract -> verify`. The bar is restraint with a visible hierarchy: one primary action, the important thing first, nothing on the screen without a job. A quiet, correct screen that holds its hierarchy at 390 and 1440 in both themes is a finish. Atmosphere, motion, and award-grade surface work are opt-in when the brief asks (named brand, `"premium"`, `"make it stunning"`, marketing page)—never by default for internal tools, dashboards, admin screens, reports, or figures. An inline standalone chart/diagram/dashboard follows the `visualize` skill when available (exempt from `DESIGN.md` gate, Lighthouse audit, and research lanes, keeping build rules, Draft guard, and lint).

## Route: name the references, read exactly those

Before the first edit, name the references the request routes to and one reason for each, then read them (`read_file`). Rows stack: take every row the request matches.

| Request | Read |
|---|---|
| Small change on an existing surface: fix, new control, restyled component, copy/spacing tweak | Project's `DESIGN.md` (or nearest styled sibling) + at most ONE design reference: the Layer A style skill in use, or `references/design/redesign-skill.md` ("this looks bad" / "improve this"). No `DESIGN.md` or sibling: `references/design/README.md` Phase 0. |
| New screen or flow in an existing project | ALSO `references/design/README.md` Phase 0 (`DESIGN.md` gate) and the Layer A skill in use. |
| New screen/flow, redesign, or design-system creation/rework | ALSO `references/design/grounding.md` (Step 0 below). |
| Greenfield with no concrete reference | `references/design/README.md` in full: gate, greenfield research lanes (`_INDEX.md`, `lazyweb.md`, `stylegallery.md`, imagen drafts), and style routing. One Layer A + one Layer B in full. |
| Concrete visual reference (screenshot, mockup, Figma, Stitch/imagen) or URL clone | `references/design/image-to-code-skill.md`; live URL to clone: `references/design/clone-from-url.md`. Reference is the contract; `/visual-qa` runs reference-fidelity mode. |
| Familiar product surface (chat thread, bubble, composer, settings list, file picker) | Pick a named shipped product with that surface and follow `references/design/clone-from-url.md`. |
| Any layout/structure change (new/reshaped region, shell, panel, split, grid, sticky bar, scroller) | `references/design/layout-skill.md` + `references/design/stylegallery.md`. Write the `Layout:` line (Brief) before code; `/visual-qa` A12 checks it. |
| Any state or flow change (loading, saving, sign-in, multi-step flow, request, restored state) | `references/perfection/state-and-flow.md`. Write the state table (Brief) before code; `/visual-qa` H12-H19 check it. |
| Paged output (PDF report, print stylesheet, headless-Chrome print, deck printed to paper) | `references/design/print-paged-media.md`: page box, fragmentation properties, atomic blocks. |
| Interaction or motion (micro-interactions, transitions, gestures, hover/press/feedback) | `references/design/interaction-skill.md` + beui.dev catalog curl recipe adapted to `DESIGN.md` motion tokens. |
| Ambience (only when brief asks: animated/shader/particle/grid bg, scroll storytelling, tilt/glow cards) | `references/design/ambience-skill.md` + react-bits retrofit checklist (reduced motion, off-screen pause, compositor-only, tokens, budget). |
| Tone outside both anchors (AI-agent UI, charts, landing sections, brutalist/Tailwind-only) | `references/design/component-catalogs.md` (catalogs, exploration procedure, licence gate). |
| Writing/modifying frontend code; auditing performance, SEO, a11y, quality | `references/perfection/README.md`, `references/perfection/craft-floor.md`, `references/perfection/detect.md` (+ `react-perf-tooling.md` for React). Target Lighthouse 100 across categories. |
| Greenfield palette, type, chart, or landing-structure lookup | `references/ui-ux-db/README.md` and its search CLI. |
| Creating/updating `DESIGN.md`; personas, critique, debt, handoff, synthetic user testing | `references/designpowers/README.md` + `lane-c-review.md`. |
| Any code change in a React project | `references/design/README.md` Phase 0.5 (react-grab/react-scan/react-doctor check) + `react-dev-tooling-skill.md`. |
| "What do shipped apps in this space look like?" / design-direction research | `references/design/lazyweb.md` + `references/design/_INDEX.md` shortlist. |
| Image-only output (product promo, poster, app-screen concept, brand board) | Use real app captures + HTML copy for product promos; generate art only for scenes with no product shot (`references/design/imagegen-frontend-web.md` / `imagegen-frontend-mobile.md` / `imagegen-brandkit.md`). |

## 0. Ground: know the product and the bar before designing

For a new screen/flow, redesign, or design-system work, run `references/design/grounding.md` first: read guidelines in full, define the ideal state for personas/journeys, and write gaps to a ledger. Small changes read the existing ledger if `DESIGN.md` has one.

## 1. Brief: decide what the screen is for before drawing it

Write this for every screen built or changed into `DESIGN.md` section 5 (`Layout:` line under section 4) or into the change description when no `DESIGN.md` exists; `/visual-qa` checks against it:

- **Primary action.** Exactly one, in prominent style; peers differ by style, never size.
- **Reference product.** For familiar surfaces, name the shipped product/interaction being matched.
- **Information priorities 1–3.** In reading order (Priority 1 lands first).
- **Left out on purpose.** Decorative badges, unactioned stat tiles, redundant subtitles/callouts omitted.
- **Required content.** Every input, datum, label, and required copy listed by name; subtraction may never drop or merge items on this list.
- **Data shape -> component.** Compare -> table; ranking -> ordered list; verdict -> conclusion banner + evidence; many items -> filter + grid; one object -> detail view + primary action.
- **Layout line.** Any layout/structure change writes one `Layout:` line (`references/design/stylegallery.md`) before coding.
- **State table.** Any state/flow change writes one row per reachable state (`references/perfection/state-and-flow.md`, including unknown) before coding.
- **Before captures.** When changing an existing UI, fix `states x widths` and capture `before` via `/visual-qa` Before/after mode BEFORE the first edit.

## 2. Build

Follow `references/design/README.md` Phase 0 first (and Phase 0.5 on React). Build tokens (`DESIGN.md` or styled sibling) before components: colour roles in both themes -> type & spacing -> components (shadcn/ui or project kit restyled with tokens). Enforce these rules:

- **Hit targets.** Touch: `>=44x44 pt` (`44 CSS px`), `8–12 pt` gap. Pointer-only: `>=24x24 CSS px` (WCAG 2.5.8), ~10 px padding beyond glyph; continuous bar-button hit areas.
- **Hierarchy.** Brief's primary action is the single prominent control; top-leading reading order; clear screen title; neither destructive nor Cancel is Enter default.
- **States.** Controls ship hover, pressed, focus-visible, and disabled states inside fixed-dimension slots (min-width sized to longest label; spinner overlays hidden label so box size never shifts). Data views ship empty (with next action), loading (immediate placeholder; spinner only >1s), error (cause beside object), and offline. Unknown states show retry—never fake empty/signed-out; late responses never overwrite a switched target.
- **Keyboard.** Reading-order focus, visible focus ring never obscured by sticky bars/overlays, Escape closes topmost overlay, Enter triggers non-destructive default, icon-only controls have accessible name + tooltip.
- **Motion.** Triggered only by interaction, state change, or arrival, on `transform`/`opacity`/`filter`; interruptible; cross-fade under `prefers-reduced-motion`.
- **Icons.** One SVG set (Lucide, Heroicons, Radix, Phosphor); never an emoji.
- **Browser surfaces.** Theme text selection, caret, visible scrollbars, focus ring, link underline offset, and tabular numerals in both themes (`references/perfection/craft-floor.md`).
- **Type & spacing floor.** Heading steps differ by `>=1.25x`; space above section heading `>=1.5x` space below; gap between groups `>=2x` gap inside a group; desktop body measure 65–75 ch; display type `<=6rem` and tracking `>=-0.04em` (unless brief route overrides). Check computed values.
- **Concrete reference = contract.** Match pixels, copy, component structure, and responsive intent unless user accepts a deviation; never weaken UX for Lighthouse points.

### Draft guard (`references/perfection/draft-guard.md`)

Keep generated tells out of the first draft (full rules in `references/perfection/draft-guard.md`): no side-accent stripes on boxes or 2px+ accent card outlines, no decorative state-less badges, no unactioned stat tiles, no invented testimonials/metrics, no prop decoration or repeated heading templates, no subtitle under every heading, no duplicated facts, no dated glass/neumorphism/mesh-gradient surfaces, no generated scaffolds (kicker above heading, icon-tile cards, hero metrics, nested cards, monospace costume, zero-offset coloured glows), and no promotional filler copy.

- **Lint before visual QA:** `bun $SKILL_DIR/scripts/perfection/check-draft-guard.ts <changed files or dirs>` (exit 1 = fix tells before proceeding).
- **Detect SDK after render (1440 & 390, reflow on):** `detectPage({ kind: "url", url }, { reflow: true })` or `bun $SKILL_DIR/scripts/detect/cli.ts --reflow <url-or-html-files>` (`references/perfection/detect.md`). Fix every error/warning before `/visual-qa`.

## 3. Subtract

After render and clean lint, audit every element: if nothing breaks for the user without it, delete it—while checking the brief's **Required content** list so nothing required disappears or merges. Record removals under `Left out on purpose`. Move secondary actions into menus or onto the objects they act on; separate groups with whitespace instead of extra boxes/borders.

## 4. Verify

Done is the `/visual-qa` gate, not your own glance. Pass `/visual-qa` the brief (`B7`), `Layout:` line (`A12`), state table (`H12–H19`), required-content list (Pass A), and `before` captures for changed UIs. Keep fix passes scoped to named regions; pass design-system decisions and debt to `/review-work` for significant work.

State the **WCAG 2.2 AA** result in the deliverable (table of PASS / FAIL / N/A + evidence; fix FAILs or record user-signed accepted debt in `DESIGN.md` section 8):
- **Contrast** (1.4.3, 1.4.11): `4.5:1` body text, `3:1` large text / icons / control edges, both themes including placeholders.
- **Focus** (2.4.7, 2.4.11): Tab through every control, screenshot rings; none missing or obscured.
- **Target size** (2.5.8): `>=24x24 CSS px` pointer targets (or non-overlapping 24 px spacing circle).
- **Keyboard** (2.1.1, 2.1.2): all actions keyboard-reachable, zero focus traps.
- **Reflow & text spacing** (1.4.10, 1.4.12): zero horizontal scroll at `320 CSS px` (except 2D tables/maps/diagrams); clean under `line-height: 1.5`, `2em` paragraph spacing, `0.12em` letter-spacing, `0.16em` word-spacing.
- **Dragging, auth, help, entry** (2.5.7, 3.3.8, 3.2.6, 3.3.7): single-pointer alternative for drag, no cognitive auth test, paste/password managers work, consistent help placement, no duplicate entry.
- **State-stable controls**: `getBoundingClientRect()` width/height identical across idle/hover/loading/success/disabled.
- **System & surfaces**: colour roles in `DESIGN.md` before components; kit provenance named; no unauthorized `backdrop-filter`, neumorphic double shadows, or mesh gradients.

On the grounded path, close the gap ledger row by row with before/after pairs.

## The reference library (`references/`)

`design/` holds `design-system-architecture.md` (`DESIGN.md` 8 sections + greenfield Research Log + gap ledger), 12 Layer A style skills, 70 Layer B brand design systems, and `_INDEX.md` (catalog of all 83). `README.md` holds the `DESIGN.md` gate, style routing, stacking rules, and Phase Final.

Layer A (pick AT MOST ONE style skill):

| File | Read when the brief says |
|---|---|
| `taste-skill.md` | Operational or neutral UI (internal tools, dashboards, admin). Default. |
| `minimalist-skill.md` | "minimal", "clean", "Notion-like", "Linear-like", "editorial". |
| `soft-skill.md` | "premium", "luxury", "calm", "elegant"; pair with high-craft Layer B (`supabase`, `linear.app`, `vercel`, `stripe`). |
| `gpt-tasteskill.md` | "Awwwards-tier", "wow factor", "cinematic", "scroll-triggered" marketing; stacks `ambience-skill.md`. |
| `brutalist-skill.md` | "brutalist", "raw", "Swiss", "experimental", "anti-design". |
| `redesign-skill.md` | Improving EXISTING UI; audit first; never greenfield. |
| `image-to-code-skill.md` | Supplied or generated image is the contract. |
| `output-skill.md` / `stitch-skill.md` (`stitch-design-example.md`) | Stack on any style skill: output completeness / Google Stitch `DESIGN.md` export. |
| `layout-skill.md` / `interaction-skill.md` / `ambience-skill.md` | Stack on any style skill; mechanics only. |
| `imagegen-frontend-web.md` / `imagegen-frontend-mobile.md` / `imagegen-brandkit.md` | Image-only output; never code. |

Layer B: when a brand/site is named (`aside`, `apple`, `stripe`, `linear.app`, `notion`, `vercel`, `claude`, `figma`, `airbnb`, `nike`, `tesla`, `spotify`, `raycast`, `revolut`, ~56 more in `_INDEX.md`), load `references/design/<brand>.md` for tokens (never copy logos/trademarks). Missing brand falls back to Layer A mood or `nexu-io/open-design`.

`perfection/`: `README.md`, `craft-floor.md`, `detect.md`, `draft-guard.md`, `state-and-flow.md`, `react-perf-tooling.md`. Lighthouse CLI (production build, mobile & desktop, median of 3–5 runs):
```bash
uv run $SKILL_DIR/scripts/perfection/lighthouse-audit.py https://localhost:3000
```

`ui-ux-db/`: `README.md` documents the search CLI (run from project dir with `-B`):
```bash
python -B $SKILL_DIR/references/ui-ux-db/scripts/search.py "<query>" --design-system -p "Project"
python -B $SKILL_DIR/references/ui-ux-db/scripts/search.py "<query>" --domain <domain>
python -B $SKILL_DIR/references/ui-ux-db/scripts/search.py "<query>" --stack <stack>
```

`designpowers/`: `README.md` routes personas, cognitive constraints, critique, debt, and synthetic user testing into `DESIGN.md`.

## When to load something else instead

| Situation | Load |
|---|---|
| Brand/style missing from `references/design/`, or "Open Design" | `nexu-io/open-design` library (137+ design skills, 150+ design systems) |
| Driving a browser for captures | `visual-qa` skill (Antigravity `/browser` or Playwright isolated profile) |
| Pure TypeScript/logic work with zero visual surface | `programming` skill alone |

## Activation

Use for any frontend, web UI, UX, visual, design, styling, layout, animation, performance, accessibility, or SEO work, and every HTML/CSS/SVG artifact rendered to PDF, print, report, figure, diagram, slide, or image. Not for backend, CLI, or pure-logic tasks with no visual surface.
