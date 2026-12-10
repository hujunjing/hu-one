# Scientific Diagram — Agent Skill

A Claude/DeepSeek-style **Skill** that turns source material into a traceable,
editable, export-ready scientific figure: extract entities and relationships
(or chart data) first, draw a layered SVG (relationship schematic or grouped
bar chart), and export 300-dpi PNG and vector PDF.

## File layout

| Path | Purpose |
|---|---|
| `SKILL.md` | The Skill (YAML frontmatter `name`/`description` + full protocol). The evaluator installs it under `/skills/weekly-skill`. |
| `scripts/make_diagram.py` | spec JSON → layered SVG + PNG/PDF export + export checks. No third-party deps to build the SVG. |
| `references/drawing-spec-schema.md` | Drawing-spec JSON schema and field rules (the traceable source of truth). |
| `references/relationship-grammar.md` | Relationship type → visual grammar (arrow / T-bar / nesting / sequence). |
| `references/export-checklist.md` | Self-check list before returning (editable source, exports, fonts, mapping, honesty). |
| `examples/example.md` | Minimal, clearly-illustrative input/output example (not a graded result). |
| `SUBMISSION.md` | Human-facing statement: problem, method, expected effect. |

## Dependencies

Building the SVG needs only Python 3 (standard library). Exporting PNG/PDF uses
the first available renderer in this order, with a matplotlib fallback:

- `cairosvg` (Python) → `rsvg-convert` → `inkscape` → headless `chromium`
  → `libreoffice` (SVG→PDF) → ImageMagick `convert` → poppler `pdftocairo` /
  Ghostscript (PDF→PNG) → **matplotlib** (draws the same spec).

A CJK-capable font is required for Chinese labels. The default font chain is
`Noto Sans CJK SC, DejaVu Sans, Arial, sans-serif`; override `page.font_family`
if the runtime lacks it (check `fc-list :lang=zh`).

## Run the helper

```bash
python3 scripts/make_diagram.py spec.json --out-dir out --name figure03
# inspect renderer + export checks
cat out/figure03.manifest.json
pdftotext out/figure03.pdf -     # text selectable?
```

Outputs: `figure03.svg` (editable, layered), `figure03.png` (300 dpi),
`figure03.pdf` (vector), `figure03.spec.json` (regenerate), `figure03.manifest.json`
(renderers + export checks + layout warnings).

Exit codes: `0` ok; `2` spec missing; `3` no SVG renderer (SVG still written,
PNG/PDF failed).

## Scope and limits

- Targets relationship / mechanism / flow / concept schematics and
  data-driven grouped bar charts (legend, axes, units); not statistical
  computation, illustration, or poster layout.
- Entity/relationship extraction is performed by the agent (guided by
  `SKILL.md`); the helper renders and checks. Correctness depends on honest
  source citation, which the Skill enforces.
- If no renderer or CJK font is available, the Skill reports it honestly and
  still delivers the editable SVG.

## License

Freely reusable; no warranty. Poppler, LibreOffice, ImageMagick, matplotlib,
Noto fonts and the runtime tools belong to their respective projects.
