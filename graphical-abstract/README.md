# Graphical Abstract — Agent Skill

A **Skill** that turns research material into a traceable, editable,
export-ready **single-page Graphical Abstract**: four panels in
question→method→result→conclusion reading order with key points, typed
entities (molecule/cell/tissue/material/device/sample with distinct shapes),
causal/flow edges, and data encoding (value→color/size/width) with a
colorblind-safe / grayscale-safe palette and a legend colorbar. Renders a
layered SVG + 300-dpi PNG + vector PDF with a glyph-to-source data map.

## File layout

| Path | Purpose |
|---|---|
| `SKILL.md` | The Skill (frontmatter + full protocol). Installed under `/skills/weekly-skill`. |
| `scripts/make_abstract.py` | spec JSON → layered SVG + PNG/PDF export + data-map + validation. No third-party deps to build the SVG. |
| `references/abstract-spec-schema.md` | Spec schema and field rules. |
| `references/entity-rules.md` | Entity kinds / shapes / hierarchy / scale. |
| `references/encoding-rules.md` | Data encoding + palettes (colorblind/grayscale) + legend colorbar. |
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
python3 scripts/make_abstract.py spec.json --out-dir out --name figure03
```

Outputs: `figure03.svg` (editable, layered, `data-source`/`data-kind`/
`data-panel`), `figure03.png` (300 dpi), `figure03.pdf` (vector, selectable
text), `figure03.spec.json`, `figure03.data-map.json` (glyph + `source_index`
+ `value`/`value_source`/encoding), `figure03.manifest.json` (renderer +
export checks + validation warnings + palette).

Exit codes: `0` ok; `2` bad/missing spec; `3` PNG/PDF export failed (SVG kept).

## Scope and limits

- Covers single-page graphical abstracts: question/method/result/conclusion
  panels + key points + typed entities + causal/flow edges + data encoding +
  colorblind/grayscale-safe palette + editable exports.
- Does **not** write the paper, run statistics, or design the experiment.
- Correctness depends on honest extraction (enforced by the Skill); the helper
  renders and validates. Missing material or software is reported, never
  fabricated.

## License

Freely reusable; no warranty. Runtime renderers and fonts belong to their
respective projects.
