---
name: graphical-abstract
description: >-
  Turn research material (paper, proposal, experimental record) into a
  traceable, editable, export-ready single-page Graphical Abstract: panels in
  question->method->result->conclusion reading order with key points, typed
  entities (molecule/cell/tissue/material/device/sample), causal/flow edges,
  and data encoding (value->color/size/width) with a colorblind-safe /
  grayscale-safe palette and a legend colorbar. Renders a layered editable SVG
  + 300-dpi PNG + vector PDF with a glyph-to-source data map. Use when the task
  asks to draw or edit a graphical abstract whose entities, relations, values,
  legend and layout must be traceable and reproducible.
---

# Graphical Abstract — Skill Protocol

Draw or edit a **single-page graphical abstract** (研究问题 → 方法 → 核心结果 →
结论) whose every entity, arrow, value and legend entry traces back to the
source. Follow this order.

## 1. Read the contract

Read `/input/case.json` and `/input/task.md`. Extract `case_id`, every
`output_contract` field (ALL must appear in `result.json`), material paths, and
figure constraints (size/dpi/panel label/title).

## 2. Read the material

Read the actual material files (paper, proposal, experimental record). Extract,
verbatim where possible:
- **question / method / result / conclusion** — the four-part main line; map
  each to a panel and keep only key points on the figure (details go to the
  caption / `notes`), see `references/abstract-spec-schema.md`;
- **entities** — molecule / cell / tissue / material / device / sample, with
  their hierarchy and scale (see `references/entity-rules.md`);
- **relations** — causal / flow / leads_to / inhibits / temporal, with exact
  direction (see the spec schema);
- **data encoding** — any value mapped to color / size / length / area
  (expression, significance, concentration, score), plus its unit and source;
- **uncertainty** — what the material does not state (missing direction, value,
  or ambiguous entity).

## 3. Build the spec

Write a JSON spec per `references/abstract-spec-schema.md`. Required discipline:
- `page` sets size/dpi/title; `encoding.palette` picks the data palette
  (default `colorblind_safe`; use `grayscale` for print-only);
- `panels` carry `kind` (question/method/result/conclusion), `order` (1..N in
  reading order), `points` (key points), `members` (entity ids), and
  `focus: true` on the core result panel; put only key points on the figure and
  the rest in `caption` (top-level figure note);
- every entity carries `kind`, `source`, and a `label` spelled as in the
  source; entity kinds map to distinct shapes (molecule circle / cell ellipse /
  device double-border …) per `references/entity-rules.md`; hierarchy uses
  `parent` (not node size);
- every edge carries `type`, `source`, and the exact direction; `from` upstream,
  `to` downstream;
- encode data into visuals: entity `value` + `color_scale` (fill), `value` +
  `size_scale` (node size), edge `value` + `width_scale` (line width); give each
  value a `value_source`;
- `legend.items` map one-to-one to the edge types used; `legend.colorbar`
  documents the color scale with `label`/`min`/`max`/`unit`/`low`/`high`.

## 4. Verify before drawing

- all four phases (question/method/result/conclusion) are present and in
  reading order, each panel has key points not paragraph text; nothing that
  belongs in the caption is forced onto the figure (put it in `caption`);
- entity kind matches what the source says (a nanoparticle is `device`, a
  cell line is `cell`, a tumor is `tissue`) — no hierarchy/scale mix-ups;
- every arrow direction is correct and every value has a source + unit;
- legend ↔ used edge types one-to-one; the colorbar matches the entity color
  scale; palette is colorblind- and grayscale-safe unless the source requires
  otherwise.

## 5. Generate

Locate this skill directory (commonly `/skills/weekly-skill`) and run:

```bash
python3 /skills/weekly-skill/scripts/make_abstract.py spec.json \
  --out-dir /app/output --name figureNN
```

The helper (no third-party deps to build the SVG) writes a **layered editable
SVG** (semantic layers, `<text>` selectable, `data-source`/`data-kind`/
`data-panel` on every glyph), **300-dpi PNG** and **vector PDF**, plus
`spec.json`, `data-map.json` (glyph ↔ source + reverse index + value/encoding)
and `manifest.json` (validation + export checks + font embedding + palette). It
runs `validate_spec` (dangling edges, duplicate ids, unknown type/kind, missing
source/label, value-without-scale, panel order, four-phase completeness,
colorbar consistency) and a layout check (overflow); the PDF is produced with a
vector converter (LibreOffice first) and checked with `pdftotext` (text
selectable) and `pdffonts` (fonts embedded).

## 6. Verify the figure

- read `manifest.json` `validation_warnings`; fix or record each honestly;
- inspect the PNG: no □ tofu, four panels in reading order, arrows direction
  correct, entity shapes distinguishable, colorbar + legend match;
- `pdftotext figureNN.pdf -` shows selectable text incl. Chinese labels.

## 7. Write result.json

Write `/app/output/result.json` with `case_id` and **every** `output_contract`
field, plus `status`, `sources` (data-map path + key source locations),
`uncertainty`, `change_record` (edits: `target`/`before`/`after`/`source`/
`reason`; unchanged glyphs keep their source), and file references.

## 8. Budget and honesty

Budget 64 requests / 900 s. Save spec + SVG early, improve incrementally.
Missing material, ambiguous direction/value, unknown entity, missing
font/renderer: report honestly in `status`/`status_reason`/`uncertainty`; never
fabricate a name, a value, a direction or a data point.
