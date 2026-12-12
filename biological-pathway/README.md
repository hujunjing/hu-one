# Biological Pathway — Agent Skill

A Claude/DeepSeek-style **Skill** that turns biological mechanism/pathway
material into a traceable, editable, export-ready pathway figure: extract
entities (gene/protein/**complex**/family/cell/compartment, with complex
double-border and family dashed shapes, synonyms/old names via `aliases`) and
typed interactions (activation/inhibition/phosphorylation/ubiquitination/
binding/recruitment/transport/cleavage), place them in cellular compartments,
encode values into color/size/linewidth (`color_scale`/`size_scale`/
`width_scale`, each value carrying a `value_source`), and render a layered
SVG + 300-dpi PNG + vector PDF with a glyph-to-source data map. The legend is
auto-completed with the data-encoding scale and an "uncertain (gray dashed)"
entry so it always matches the figure.

## File layout

| Path | Purpose |
|---|---|
| `SKILL.md` | The Skill (frontmatter + full protocol). Installed under `/skills/weekly-skill`. |
| `scripts/make_pathway.py` | spec JSON → layered SVG + PNG/PDF export + data-map + validation. No third-party deps to build the SVG. |
| `references/pathway-spec-schema.md` | Spec schema and field rules. |
| `references/interaction-grammar.md` | Interaction verb → arrow/T-bar/marker mapping. |
| `references/naming-rules.md` | Gene/protein/species/complex naming. |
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
python3 scripts/make_pathway.py spec.json --out-dir out --name figure03
```

Outputs: `figure03.svg` (editable, layered, `data-source`/`data-kind`, complex
double-border / family dashed / aliases "aka:" line / value-encoded fill+size+
width, legend auto-completed with the encoding scale + uncertainty),
`figure03.png` (300 dpi), `figure03.pdf` (vector, selectable text),
`figure03.spec.json`, `figure03.data-map.json` (glyph + `source_index` +
`value`/`value_source`/encoding), `figure03.manifest.json` (renderer + export
checks + validation warnings).

Exit codes: `0` ok; `2` bad/missing spec; `3` PNG/PDF export failed (SVG kept).

## Scope and limits

- Covers biological mechanism/pathway figures: entities + typed interactions +
  compartments + feedback loops + legend/data encoding + editable exports.
- Does **not** do statistics, experiment design, or paper layout/beautification.
- Correctness depends on honest extraction (enforced by the Skill); the helper
  renders and validates. Missing material or software is reported, never
  fabricated.

## License

Freely reusable; no warranty. Runtime renderers and fonts belong to their
respective projects.
