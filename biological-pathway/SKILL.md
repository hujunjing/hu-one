---
name: biological-pathway
description: >-
  Turn biological mechanism/pathway material (text, paper) into a traceable,
  editable, export-ready pathway figure. Extract biological entities (gene /
  protein / complex / cell / compartment) and typed interactions (activation,
  inhibition, phosphorylation, ubiquitination, binding, recruitment, transport,
  cleavage), lay them out with cellular compartments and feedback loops, and
  render a layered editable SVG + 300-dpi PNG + vector PDF with a glyph-to-
  source data map. Use when the task asks to draw or edit a mechanism or
  pathway whose entities, arrow semantics, direction and compartment placement
  must be traceable to the source, with editable files plus compliant exports.
---

# Biological Pathway — Skill Protocol

Draw or edit a **biological mechanism / pathway** whose every entity, arrow,
compartment and data encoding traces back to the source. Follow this order.

## 1. Read the contract

Read `/input/case.json` and `/input/task.md`. Extract `case_id`, the
`output_contract` fields (ALL must appear in `result.json`), material paths,
figure constraints (size/dpi/style/language/panel label).

## 2. Read the material

Read the actual material files (text, paper PDF). Extract, verbatim where
possible:
- **entities** — gene vs protein vs complex/family vs cell type vs
  subcellular compartment (receptor, transcription factor, kinase, ligand…);
- **interactions** — the exact verb: 促进/抑制/磷酸化/去磷酸化/泛素化/乙酰化/
  甲基化/结合/募集/转运/切割/激活 (see `references/interaction-grammar.md`);
- **direction & topology** — upstream→downstream, receptor→intracellular→
  nucleus, membrane/compartment placement, branches, feedback loops;
- **data encoding** — any value mapped to color/linewidth/node size (expression,
  significance, confidence, time), plus its source;
- **uncertainty** — what the material does not state (direction missing,
  ambiguous entity name, conflicting statements).

## 3. Build the pathway spec

Write a JSON spec per `references/pathway-spec-schema.md`. Required discipline:
- every entity carries `kind` (`gene`/`protein`/`complex`/`family`/`cell`/
  `compartment`/`ligand`/`receptor`/`rna`/`metabolite`), `source`, and a
  `label` spelled as in the source; genes/RNA set `italic: true`; synonyms/old
  names go in `aliases` (rendered as "aka: …" and kept in the data map), never
  as duplicate nodes; `complex` renders as a double-border box and `family` as
  a dashed box, so do not reuse `protein` for them;
- every edge carries `type` (from the interaction grammar), `source`, and the
  exact directional verb; `from`/`to` follow the pathway direction;
- encode data into visuals, not just text: entity `value` + `color_scale`
  (fill = expression/significance heat), `value` + `size_scale` (node size),
  edge `value` + `width_scale` (linewidth = strength); give each value a
  `value_source` (defaults to the entity/edge `source`) — the legend
  auto-appends the color/width scale so it always matches the figure;
- compartments go in `groups` with `kind` (`extracellular`/`membrane`/
  `cytoplasm`/`nucleus`/`organelle`) and their `members`; cross-membrane
  receptors sit on the membrane, not inside it;
- `legend` items map one-to-one to the interaction types actually used;
- `page` sets size/dpi/panel label; `style` may override fonts/colors.

## 4. Verify before drawing (this is where most failures live)

- gene names italic, protein names upright; species prefix / synonyms resolved
  per `references/naming-rules.md`;
- each interaction type matches the source verb and renders with the right
  arrow/T-bar/marker (phosphorylation shows "P", ubiquitination "Ub", …);
- direction is not reversed; receptors on membrane, transcription factors in
  nucleus; feedback loops closed;
- legend ↔ used interaction types one-to-one; any color/size encoding has a
  source and appears in the legend.

## 5. Generate

Locate this skill directory (commonly `/skills/weekly-skill`) and run:

```bash
python3 /skills/weekly-skill/scripts/make_pathway.py spec.json \
  --out-dir /app/output --name figureNN
```

The helper (no third-party deps to build the SVG) writes a **layered editable
SVG** (semantic layers, `<text>` selectable, `data-source`/`data-kind` on every
glyph), **300-dpi PNG** and **vector PDF**, plus `spec.json`, `data-map.json`
(glyph ↔ source + reverse index + encoding) and `manifest.json` (validation +
export checks). It also runs `validate_spec` (dangling edges, duplicate ids,
unknown interaction type, missing source/label, legend mismatch).

## 6. Verify the figure

- read `manifest.json` `validation_warnings`; fix or record each honestly;
- inspect the PNG: no □ tofu, compartments correctly placed, arrow/T-bar/P/Ub
  markers distinguishable, feedback loop visible, legend matches;
- `pdftotext figureNN.pdf -` shows selectable text incl. Chinese/Greek labels.

## 7. Write result.json

Write `/app/output/result.json` with `case_id` and **every** `output_contract`
field, plus `status`, `sources` (data-map path + key source locations),
`uncertainty`, `change_record` (edits: `target`/`before`/`after`/`source`/
`reason`; unchanged glyphs keep their source), and file references.

## 8. Budget and honesty

Budget 64 requests / 900 s. Save spec + SVG early, improve incrementally.
Missing material, ambiguous direction, unknown entity, missing font/renderer:
report honestly in `status`/`status_reason`/`uncertainty`; never fabricate a
name, a direction or a data value.
