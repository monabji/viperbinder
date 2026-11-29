# UI note

## Direction

A field notebook, not a dashboard. The PRD's palette (bone `#F1EADF`, ink
`#101A16`, viper green `#6C8A5A`, rust `#B5452A`, amber `#D9A441`) and type
(Fraunces display, IBM Plex Sans body, IBM Plex Mono metrics) are used
literally. The structural language is a ruled ledger with a specimen plate, not
a grid of rounded cards.

- **Hero.** The headline is the product claim, with the coverage figures as a
  ruled definition list. The right-hand plate shows the top-ranked predicted
  complex, labelled "Plate I" and stamped "computational candidate".
- **Workspace.** A sticky left rail holds the toxin index, ranking weights and
  filters. The right side is the ledger: rank, candidate, toxin, four numeric
  columns and a confidence bar. The table is the primary object.
- **Detail.** A structure plate, an eight-cell metric grid, component scores, the
  sequence with predicted interface positions marked, and the cross-reactivity
  matrix. Every metric has its unit or caveat in small type.
- **Methods.** A two-column field report: 68-character prose and a margin column
  with provenance, stack and the every-screen caveat.
- **Caveat.** The dark strip under the masthead is part of the chrome, not a
  dismissible banner. It is repeated in the candidate detail and in the printed
  report.

## Responsive behaviour

| Width | Behaviour |
|---|---|
| ≥ 1080 px | Rail + ledger side by side; detail is a two-column grid |
| 880–1080 px | Rail narrows; detail becomes one column |
| 620–880 px | Rail becomes a grid of toxin cards above the ledger |
| ≤ 620 px | Ledger table becomes stacked cards with labels; detail is one column; the viewer is 320 px tall |

Tested at 390 px and 1440 px in headless Chromium (screenshots in
`docs/screenshots/`).

## Accessibility

- Every input has a label; the target index is a real radio group.
- Rows are keyboard focusable (`tabindex="0"`) and open on Enter/Space; the
  shortlist button has an `aria-pressed` state and an explicit label.
- Focus rings are visible (`:focus-visible`, blue outline) and the skip link is
  the first tab stop.
- The heatmap always prints the number; colour is a second channel with a legend.
- Body text contrast: ink on bone is about 14:1; the muted grey is only used for
  secondary labels at 11–13 px and is checked against the paper background.
- `prefers-reduced-motion` disables the view transition; 3Dmol spin is opt-in.

## States

- Loading: the ledger subtitle reads "Loading the atlas…".
- Empty: a written instruction and a "Clear filters" action.
- Error: the failing URL and a retry button; the 3D panel names the missing
  structure path instead of showing a blank canvas.
- No 3Dmol (CDN blocked): the structure panel reports the file path.

## Print

`#/shortlist` renders a comparison report with the caveat in a bordered box; the
print stylesheet removes navigation, masthead, footer and controls, and keeps the
report. `#/report/<id>` is a single-candidate report. Both use `window.print()`.

## Data flow

The static app reads `../data/candidates.json` and
`../data/cross_reactivity.json`. If `window.VB_API` is set by `web/config.js`,
shortlists are also POSTed to the Lambda API. The browser keeps the shortlist in
`localStorage` and in the URL fragment (`#/shortlist?ids=VB-001,VB-002`), so a
share link works without a login. Filtering, weight changes and re-ranking happen
in the browser from the exported component scores; the API has the same filters
for programmatic use.
