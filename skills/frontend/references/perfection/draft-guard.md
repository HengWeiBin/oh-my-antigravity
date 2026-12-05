# Draft Guard: Tells Kept Out of the First Draft

Some generated tells regenerate by default, so keep them out of the first draft rather than leaving them for QA to catch:

- **No coloured bar on one side of a box, rounded or square, and no accent outline on a rounded card (decorative or state).** A card, callout, warning, cover block, stat tile, testimonial, alert, or list row never carries a coloured stripe on one side (`border-left: 4px solid <accent>`, `border-l-4 border-indigo-500`, a coloured `::before`/`::after` bar, an inset `box-shadow` stripe, or a hard-stop gradient band along one edge), nor a 2px-or-wider accent outline (`border: 2px solid var(--primary)`, `ring-2 ring-indigo-500`, inset ring), nor an accent underline under a heading/tab/link (use a neutral 1px rule, or set text in the accent ink). Give identity via tonal surface, accent-ink heading, leading glyph, or spacing. Encode state with one ink at varying alphas, a check glyph for selection, and tonal layering for focus. Allowed coloured edges: keyboard `focus-visible` rings, form validation states, neutral 1px hairlines/dividers, table rules, and blockquote neutral rules.
- **No decorative badge without a state behind it.** A pill, chip, or tag appears only when carrying a value that changes (status, count, filter category). `"New"`, `"Pro"`, or `"AI-powered"` on a static heading is decoration.
- **No stat tile without a decision behind it.** A number earns a tile only when someone acts on it; four summary tiles above a table that already shows those numbers are filler.
- **No invented proof.** Testimonials, quotes, customer logos, ratings, user counts, and prices come from the project or stay out (or ship as an empty owner-filled slot).
- **No prop decoration.** Tilted devices, floating reassurance cards, decorative coordinates, sparkles, and ornaments are filler; product previews show real readable product state.
- **No repeated formula.** Do not repeat one heading gimmick (serif + italic accent, gradient word, headline-subtitle pair) or one stock image across every section.
- **No subtitle under every heading.** Keep a subtitle only where the heading alone would be misread.
- **One fact, one place.** Never duplicate the same conclusion in a banner and callout, or repeat a label as its placeholder.
- **No dated or borrowed surface.** Glass/blur panels, neumorphism, mesh-gradient heroes, heavy drop shadows, and 2019 SaaS illustrations ship only when the brief or a concrete reference supplies them.
- **No generated scaffold.** No kicker label above a heading, no icon tile stacked over a heading in a grid of same-size cards, no hero metric without a decision, no card inside a card, no neutral gray text on a coloured surface, no monospace as a "technical" costume, and no zero-offset coloured glow standing in for a shadow (`references/perfection/craft-floor.md` gives the replacements).
- **No promotional copy.** Interface copy states what a thing is or does. Strip marketing words (`"seamlessly"`, `"effortlessly"`, `"smart"`, `"powerful"`, `"at a glance"`, `"supercharge"`, `"한눈에"`, `"손쉽게"`, `"스마트한"`, `"효율적으로"`, `"간편하게"`).

## Mandatory Pre-QA Checks

1. **Draft-guard lint before visual QA:**
   `bun $SKILL_DIR/scripts/perfection/check-draft-guard.ts <changed files or dirs>`
   Exit 1 means a tell is in the draft—remove it before proceeding.
2. **Detect SDK after render (1440 & 390, reflow on):**
   `detectPage({ kind: "url", url }, { reflow: true })` or `bun $SKILL_DIR/scripts/detect/cli.ts --reflow <url-or-html-files>`
   Fix every error and warning before `/visual-qa`; record a decision for each advisory.
