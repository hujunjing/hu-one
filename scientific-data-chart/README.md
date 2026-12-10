# Scientific Data Chart — Agent Skill

A Claude/DeepSeek-style **Skill** that turns source data into a traceable,
editable, export-ready scientific **data chart** (bar / line / scatter / box /
heatmap / multi-panel): extract values, errors, units and sample sizes from the
actual source, render with matplotlib, and deliver a layered SVG + 300-dpi PNG +
vector PDF plus a glyph-to-source map and validation warnings.

## File layout

| Path | Purpose |
|---|---|
| `SKILL.md` | The Skill (frontmatter + full protocol). The evaluator installs it under `/skills/weekly-skill`. |
| `scripts/make_chart.py` | spec JSON → chart + editable SVG/PNG/PDF + data-map + export checks. Depends only on matplotlib (+ numpy/PIL for checks). |
| `references/chart-spec-schema.md` | Spec JSON schema and per-kind fields. |
| `references/style-presets.md` | Reusable journal style presets (nature/cell/aaas) + export presets. |
| `references/validation-checklist.md` | Pre-draw and script checks (value↔glyph, units, legend, error/n, source, export). |
| `examples/example.md` | Minimal, clearly-illustrative input/output example (not a graded result). |
| `SUBMISSION.md` | Human-facing statement: problem, method, expected effect. |

## Dependencies

- Python 3, `matplotlib` (SVG/PNG/PDF backend), `numpy`. `PIL` and `pdftotext`
  are used only for export checks and degrade to honest notes if absent.
- A CJK-capable font for Chinese labels; the script auto-discovers it via
  `fc-match` / the matplotlib font list, and falls back to DejaVu Sans.

## Run

```bash
python3 scripts/make_chart.py spec.json --out-dir out --name figure03
```

Outputs: `figure03.svg` (editable, text as `<text>`, per-glyph `gid`),
`figure03.png` (300 dpi), `figure03.pdf` (vector, selectable text),
`figure03.spec.json`, `figure03.data-map.json`, `figure03.manifest.json`.

Exit codes: `0` ok; `2` bad/missing spec; `3` PNG/PDF export failed (SVG still
written).

## Scope and limits

- Covers data-chart generation and source-preserving editing (bar, line,
  scatter, box, heatmap, multi-panel), style presets, label/unit/magnitude/
  legend/error/sample-size validation, and glyph↔source mapping.
- Does **not** do statistical computation (p-values, significance tests,
  normalization) — values are plotted exactly as given in the source.
- Scientific correctness depends on honest extraction, which the Skill
  enforces; the helper renders and validates. Missing data or software is
  reported, never fabricated.

## License

Freely reusable; no warranty. matplotlib, numpy, Noto fonts and runtime tools
belong to their respective projects.
