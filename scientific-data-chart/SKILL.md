---
name: scientific-data-chart
description: >-
  Turn source data into a traceable, editable, export-ready scientific data
  chart (bar / line / scatter / box / heatmap / multi-panel). Extract values,
  errors, units and sample sizes from the actual source, render with
  matplotlib into a layered editable SVG + 300-dpi PNG + vector PDF, and write
  a glyph-to-source data map and validation warnings. Use when the task asks to
  generate or edit a figure whose bar heights, point positions, color scale,
  box statistics or error bars must be traceable to source fields/rows, and
  when editable source files plus compliant exports are required.
---

# Scientific Data Chart — Skill Protocol

Generate or edit a **data chart** whose every glyph (bar, point, cell, box,
error bar) traces back to a source field/row. Follow this order; do not skip
the verification step.

## 1. Read the contract

Read `/input/case.json` and `/input/task.md`. Extract:
- `case_id` and the requested `output_contract` fields (must ALL appear in
  `result.json`).
- material paths (CSV/TSV/XLSX, data table in a PDF/text, or inline table).
- figure constraints: chart kind, size (`width_mm`/`height_mm`), dpi, target
  journal/style, language, panel label(s).

## 2. Read the source data

Read the actual material files. For tables, read every cell as it is: numbers,
categories, series names, error values, units, sample sizes, significance
(p-values or stars). Never fill in a missing value, gene name, concentration
or unit from memory. For PDF data tables, use the text layer first, then the
rendered page; transcribe the exact cells.

## 3. Build the chart spec

Write a JSON spec per `references/chart-spec-schema.md`. Required discipline:
- every `series` carries `source` (file / table / field / row or cell range);
- `errors` and their `error_kind` (`SD`/`SEM`/`CI`), plus `n`, come from the
  source and are declared explicitly;
- `x_label` / `y_label` include the **unit** in parentheses (e.g. `Level
  (ng/mL)`); heatmap uses `color_label` for the color scale;
- `significance` entries carry `p` or `stars` and a `source`;
- `style` names a preset (`nature`/`cell`/`aaas`) or gives an inline override
  (see `references/style-presets.md`); `page` sets size/dpi/panel label.
- `material` records the source path and (if available) its `sha256`
  (`sha256sum <file>`), so the data version is reproducible.

For an **edit** task, load the existing `.spec.json` (or reconstruct the spec
from the editable source), apply only the requested change, keep every
unchanged glyph's `source`, and record before/after in `change_record`.

## 4. Verify before drawing

Check the spec against the source (this is where most failures live):
- each plotted value equals the source cell (bar height / point y / cell
  value / box stat);
- legend labels map one-to-one to series, and series count == legend count;
- units and magnitude are correct (μM vs mM vs ng/mL; no 1000x slip);
- `error_kind` matches what the source reports (SD ≠ SEM ≠ CI); `n` is present
  when errors are shown;
- scientific entity names (gene/protein/species/compound) are spelled as in
  the source.

## 5. Generate

Locate this skill directory (commonly `/skills/weekly-skill`; confirm with
`ls`) and run:

```bash
python3 /skills/weekly-skill/scripts/make_chart.py spec.json \
  --out-dir /app/output --name figureNN
```

The helper (matplotlib; no other third-party deps) renders the chart kind
(bar/line/scatter/box/heatmap, or `panels` composition), adds error bars,
significance brackets and n annotations, and writes:

- `figureNN.svg` — editable source (text as `<text>`, per-glyph `gid`);
- `figureNN.png` — 300 dpi raster;
- `figureNN.pdf` — vector, embedded fonts, selectable text;
- `figureNN.spec.json` — normalized spec (regenerate/edit);
- `figureNN.data-map.json` — **glyph ↔ source** bidirectional map;
- `figureNN.manifest.json` — renderer, export checks, validation warnings.

## 6. Verify the figure

- Read `figureNN.manifest.json`; every `validation_warnings` entry is either
  fixed or recorded honestly as `uncertain`/`partial`.
- Look at the PNG: no missing glyphs (□), no overlapping labels, error bars
  and significance brackets correct, panels aligned.
- `pdftotext figureNN.pdf -` shows selectable text including units and any
  Chinese/Greek labels.

## 7. Write result.json

Write `/app/output/result.json` with:
- `case_id` and **every** `output_contract` field;
- `status` (`success`/`partial`/`failed`), `sources` (the data-map path and
  key source locations), `uncertainty` (what is missing/uncertain), and
  `change_record` (each step with `target`, `before`, `after`, `source`,
  `reason`; unchanged glyphs keep their original `source`);
- file references to the editable source and exports.

## 8. Budget and honesty

Budget is 64 requests / 900 s. Save the spec and SVG early, then improve
incrementally. If matplotlib, a renderer or a CJK font is missing, report it
honestly in `status`/`status_reason` and still deliver the spec + any editable
source produced. Never fabricate data, a score, or missing software state.
