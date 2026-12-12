# Apparatus & Technical Route — Agent Skill

An Agent **Skill** that turns experimental-setup and research-workflow material
into a traceable, editable, export-ready figure: apparatus components + their
parameters and **interfaces (ports)** + **assembly hierarchy** (`assembly`/
`parent`), typed flows (material/energy/information + reflux + waste + uncertain),
numbered operation steps incl. **parallel branches** (`fork`/`join` +
`step_suffix`), and stages/milestones with **method / inputs-outputs / depends_on**
for technical routes. Values can be encoded into color/linewidth (`color_scale`/
`width_scale`). Renders a layered SVG + 300-dpi PNG + vector PDF with a
glyph-to-source map.

## File layout

| Path | Purpose |
|---|---|
| `SKILL.md` | The Skill (frontmatter + full protocol). Installed under `/skills/weekly-skill`. |
| `scripts/make_route.py` | spec JSON → layered SVG + PNG/PDF export + data-map + validation. No third-party deps to build the SVG. |
| `references/route-spec-schema.md` | Spec schema and field rules. |
| `references/connection-grammar.md` | Flow/connection type → arrow/line-style mapping. |
| `references/component-rules.md` | Component kinds, shapes, parameters, step numbering. |
| `references/export-checklist.md` | Pre-delivery self-check. |
| `examples/example.md` | Minimal illustrative example (not a graded result). |
| `SUBMISSION.md` | Problem / method / expected effect. |

## Dependencies

Building the SVG needs only Python 3 (standard library). Exporting PNG/PDF uses
the first available renderer (cairosvg → rsvg-convert → inkscape → chromium →
libreoffice → ImageMagick) with a matplotlib fallback. A CJK font is required
for Chinese labels (auto-discovered; falls back to DejaVu Sans).

## Run

```bash
python3 scripts/make_route.py spec.json --out-dir out --name figure03
```

Outputs: `figure03.svg` (editable, layered, `data-source`/`data-kind`/`data-port`),
`figure03.png` (300 dpi), `figure03.pdf` (vector, selectable text),
`figure03.spec.json`, `figure03.data-map.json` (glyph + `source_index` +
value/assembly/dependency), `figure03.manifest.json` (renderer + export checks +
validation warnings).

Exit codes: `0` ok; `2` bad/missing spec; `3` PNG/PDF export failed (SVG kept).

## Scope and limits

- Covers apparatus/flow/technical-route figures: components + parameters +
  ports + assembly nesting + typed flows + numbered steps + parallel branches +
  stages/milestones with dependencies + value encoding + editable exports.
- Does **not** analyze data/fit numbers, judge whether the experiment itself is
  sound, or adapt to journal layout.
- Correctness depends on honest extraction (enforced by the Skill); the helper
  renders and validates. Missing material or software is reported, never
  fabricated.

## License

Freely reusable; no warranty. Runtime renderers and fonts belong to their
respective projects.