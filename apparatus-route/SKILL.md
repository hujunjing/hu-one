---
name: apparatus-route
description: >-
  Turn experimental-setup and research-workflow material into a traceable,
  editable, export-ready apparatus, flow or technical-route figure. Extract
  components/units and their interfaces and parameters, typed flows (material,
  energy, information, reflux, waste), numbered operation steps, and
  stages/milestones; render a layered editable SVG + 300-dpi PNG + vector PDF
  with a glyph-to-source data map. Use when the task asks to draw or edit an
  experimental apparatus, a process flow, an operation sequence or a technical
  route whose parts, connections, step order and material flow must be
  traceable to the source, with editable files plus compliant exports.
---

# Apparatus & Technical Route — Skill Protocol

Draw or edit an **experimental apparatus / process flow / technical route**
whose every component, connection, step order, flow direction and stage traces
back to the source. Follow this order.

## 1. Read the contract

Read `/input/case.json` and `/input/task.md`. Extract `case_id`, the
`output_contract` fields (ALL must appear in `result.json`), material paths,
figure constraints (size/dpi/style/language/panel label, figure kind).

## 2. Read the material

Read the actual material files (paper methods, apparatus list, process
description, research plan). Extract, verbatim where possible:
- **components / units** — each apparatus part with its name, quantity,
  interface (which port connects to what), and parameters (flow rate,
  temperature, volume, pressure, concentration…) with source; keep any
  part→subunit→assembly containment hierarchy from the material;
- **connections** — the material/energy/information flow, direction, line type
  (see `references/connection-grammar.md`): solid material, dashed energy,
  dotted information/control, curved reflux/recycle, waste/discharge;
- **steps** — operation sequence: number them 1..N exactly as the text orders
  them, keep branches/loops/per termination conditions (decision diamonds,
  end/termination nodes); parallel branches get `fork`/`join` + `step_suffix`;
- **stages & milestones** — for technical routes: stage goal, method, input/
  output, dependency, milestone within each stage;
- **data encoding** — any value the text maps to color/size/linewidth (flow
  rate, temperature, pressure…) plus its scale and source;
- **uncertainty** — what the material does not state (missing direction,
  ambiguous part, conflicting numbers).

## 3. Build the spec

Write a JSON spec per `references/route-spec-schema.md`. Required discipline:
- every entity carries `kind` (`vessel`/`pump`/`valve`/`reactor`/`column`/
  `sensor`/`instrument`/`step`/`milestone`/`waste`/`stage`…), `source`, and a
  `label` spelled as in the source; parameters go in `params` with
  `key`/`value`/`source`;
- `shape: cylinder` for tanks/vessels, `diamond` for milestones, `rounded_rect`
  otherwise; choose shape by what the part is, not by looks alone;
- every edge carries `type` (from the connection grammar), `source`, and the
  exact flow direction; `from` upstream, `to` downstream; reflux/recycle uses
  `reflux`/`recycle` so it renders as a curved back arrow;
- flow steps set `step_number` 1..N in text order; branches and loops kept as
  real edges, not merged; decisions use `kind: decision` (diamond), end points
  use `kind: end`/`termination`; parallel branches use `kind: fork`/`join`
  bars plus `step_suffix` (`3a`/`3b`) on the branch steps;
- part ports go in `ports` (`id`/`side`/`label`); connect edges to the exact
  interface with `from_port`/`to_port` so pipes align to ports, not centers;
- encode data into visuals, not just text: entity `value` + `color_scale`
  (value → fill color), edge `value` + `width_scale` (value → linewidth);
- apparatus containment goes in `groups` with `kind: assembly` (or `unit`) and
  `members`, nested via `parent`; stages go in `groups` with `kind: stage`,
  `goal`, `methods`, `inputs`/`outputs`, `depends_on` and their `members`;
- `legend` items map one-to-one to the flow types actually used.

## 4. Verify before drawing

- part names / quantities match the material; parameters (flow/temp/volume…)
  match the text; interfaces align;
- every arrow direction is correct (material flows from source to reactor, not
  reversed); reflux/recycle/waste distinguished; no dangling arrows;
- step numbers 1..N match the text order; no duplicate/self-loop;
- stage→milestone hierarchy and dependencies are real;
- legend ↔ used flow types one-to-one; any color/line-style encoding has a
  source and appears in the legend.

## 5. Generate

Locate this skill directory (commonly `/skills/weekly-skill`) and run:

```bash
python3 /skills/weekly-skill/scripts/make_route.py spec.json \
  --out-dir /app/output --name figureNN
```

The helper (no third-party deps to build the SVG) writes a **layered editable
SVG** (semantic layers, `<text>` selectable, `data-source`/`data-kind` on every
glyph), **300-dpi PNG** and **vector PDF**, plus `spec.json`, `data-map.json`
(glyph ↔ source + reverse index + encoding) and `manifest.json` (validation +
export checks). It also runs `validate_spec` (dangling edges, self-loops,
unknown flow type, duplicate step numbers, missing source/label, legend
mismatch).

## 6. Verify the figure

- read `manifest.json` `validation_warnings`; fix or record each honestly;
- inspect the PNG: no □ tofu, cylinders/tanks shaped right, arrow/T-bar/dashed/
  dotted/curved-reflux distinguishable, step badges 1..N, stages+milestones
  visible, legend matches;
- `pdftotext figureNN.pdf -` shows selectable text incl. Chinese labels and
  parameters.

## 7. Write result.json

Write `/app/output/result.json` with `case_id` and **every** `output_contract`
field, plus `status`, `sources` (data-map path + key source locations),
`uncertainty`, `change_record` (edits: `target`/`before`/`after`/`source`/
`reason`; unchanged glyphs keep their source), and file references.

## 8. Budget and honesty

Budget 64 requests / 900 s. Save spec + SVG early, improve incrementally.
Missing part/parameter, ambiguous direction, conflicting numbers, missing
font/renderer: report honestly in `status`/`status_reason`/`uncertainty`; never
fabricate a part, a flow direction, a step or a parameter value.