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

## 1. Read the contract FIRST (hard first step)

Read `/input/case.json` and `/input/task.md`. Record verbatim:
- `case_id`;
- **every field of `output_contract`** — these MUST appear in `result.json`
  verbatim (same names, same types, no omission, no renaming). If a field is
  missing/ambiguous/conflicting, record it in `uncertainty` instead of guessing;
- material paths and figure constraints (size/dpi/panel label/title).

Do not skip this step. An incomplete `output_contract` in `result.json` is the
single most common cause of a low completeness/verifiability score.

## 2. Read the material (no template copying)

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

**Red line — never copy the examples in this skill** (`references/
abstract-spec-schema.md` and `examples/example.md` contain placeholder content
like 实体A / 材料第X页 / 示例材料, for syntax only). Every entity, edge, value
and label in the final figure must be derived from the **actual case material**
and carry its source location. A figure made of copied example content scores
zero for correctness and gain.

## 3. Build the spec

Start from this **minimal skeleton** and fill it from the material (do not write
a full spec from scratch; only add fields you actually need):

```json
{
  "case_id": "<from case.json>",
  "page": {"width_mm": 174, "height_mm": 112, "dpi": 300},
  "encoding": {"palette": "colorblind_safe"},
  "panels": [
    {"id": "q", "kind": "question",  "order": 1, "points": ["…"], "members": ["…"], "source": "…"},
    {"id": "m", "kind": "method",    "order": 2, "points": ["…"], "members": ["…"], "source": "…"},
    {"id": "r", "kind": "result",    "order": 3, "points": ["…"], "members": ["…"], "source": "…", "focus": true},
    {"id": "c", "kind": "conclusion","order": 4, "points": ["…"], "members": ["…"], "source": "…"}
  ],
  "entities": [
    {"id": "e1", "label": "…", "kind": "tissue", "value": 0.8,
     "color_scale": {"min": 0, "max": 1}, "value_source": "…", "source": "…"}
  ],
  "edges": [{"from": "e1", "to": "e2", "type": "leads_to", "source": "…"}],
  "legend": {"items": [{"label": "因果", "type": "causal"}],
             "colorbar": {"label": "…", "min": 0, "max": 1, "unit": "…"}},
  "caption": ["图注：…（来自材料的条件/对照说明）"]
}
```

Required discipline (see `references/abstract-spec-schema.md` for full fields):
- `page` sets size/dpi/title; `encoding.palette` default `colorblind_safe`
  (`grayscale` for print-only);
- `panels` carry `kind` (question/method/result/conclusion), `order` (1..N
  reading order), `points` (key points), `members` (entity ids), `focus: true`
  on the core result panel; put only key points on the figure and the rest in
  `caption`;
- every entity carries `kind`, `source`, and a `label` spelled as in the source;
  hierarchy uses `parent` (not node size);
- every edge carries `type`, `source`, and the exact direction; `from` upstream,
  `to` downstream;
- **data encoding is required, not optional**: encode at least one core result
  as a visual channel — entity `value` + `color_scale` (fill) and/or `value` +
  `size_scale` (node size) and/or edge `value` + `width_scale` (line width) —
  each value with a `value_source`, and give that scale a matching
  `legend.colorbar` (label/min/max/unit/low/high);
- `legend.items` map one-to-one to the edge types used.

The helper tolerates missing fields (it warns instead of crashing), but a figure
with no data encoding and no colorbar fails direction 3.

## 4. Verify before drawing (sentence-level traceback)

Run this checklist on the spec **before** rendering:

- all four phases (question/method/result/conclusion) are present and in
  reading order, each panel has key points not paragraph text; nothing that
  belongs in the caption is forced onto the figure (put it in `caption`);
- **each entity** maps to a sentence in the material that names it; if no
  sentence names it, it is a fabrication — drop it or move it to `uncertainty`;
- **each edge** maps to a sentence in the material that states the relation
  **in that direction** (A → B means the material says A acts on/leads to B,
  not the reverse);
- **each value** maps to a number in the material with its unit and condition;
  if the number is not found, do not draw it — record it in `uncertainty`;
- entity kind matches what the source says (a nanoparticle is `device`, a
  cell line is `cell`, a tumor is `tissue`) — no hierarchy/scale mix-ups;
- legend ↔ used edge types one-to-one; the colorbar matches the entity color
  scale; palette is colorblind- and grayscale-safe unless the source requires
  otherwise.

## 5. Generate

Write `spec.json` to `/app/work`, then locate the helper and run it. The helper
is `scripts/make_abstract.py` under this skill's directory; try in order:

```bash
SKILL_DIR=/skills/weekly-skill
[ -f "$SKILL_DIR/scripts/make_abstract.py" ] || SKILL_DIR=$(dirname "$(find / -name make_abstract.py -path '*scripts*' 2>/dev/null | head -1)")
python3 "$SKILL_DIR/scripts/make_abstract.py" /app/work/spec.json \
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

Write `/app/output/result.json`. Required structure:

```json
{
  "case_id": "<verbatim from case.json>",
  "status": "success|partial|failed",
  "status_reason": "…(one line, honest)",
  "<output_contract field 1>": "…",
  "<output_contract field 2>": "…",
  "result": {
    "figure": {"svg": "figureNN.svg", "png": "figureNN.png", "pdf": "figureNN.pdf"},
    "data_map": "figureNN.data-map.json",
    "manifest": "figureNN.manifest.json",
    "spec": "figureNN.spec.json"
  },
  "sources": [{"path": "figureNN.data-map.json",
               "note": "每个实体/边/面板/数值 → 材料页码或段落"}],
  "uncertainty": [],
  "change_record": []
}
```

Rules:
- copy **every** `output_contract` field from `/input/case.json` verbatim (same
  key, same type); the extra `result`/`sources`/`uncertainty`/`change_record`
  fields above are defensive additions, not substitutes;
- `status` is `success` only if all four phases + at least one data encoding +
  editable SVG/PNG/PDF + data-map were produced; otherwise `partial`/`failed`
  with the missing piece named in `status_reason`;
- `uncertainty` lists each unresolved item (missing direction/value, ambiguous
  entity, missing source) with `item`/`level`/`reason`;
- `change_record` records edits as `target`/`before`/`after`/`source`/`reason`;
  unchanged glyphs keep their original source.

## 8. Budget and honesty

Budget 64 requests / 900 s. Save spec + SVG early, improve incrementally.
Missing material, ambiguous direction/value, unknown entity, missing
font/renderer: report honestly in `status`/`status_reason`/`uncertainty`; never
fabricate a name, a value, a direction or a data point.
