---
name: scientific-diagram
description: >-
  Generate or edit scientific relationship schematics, mechanism and flow
  diagrams from source material, and deliver both an editable layered SVG and
  compliant PNG/PDF exports. Use whenever the task input is scientific text,
  a data table, or a sketch describing entities and their interactions, and the
  goal is a diagram whose every node, arrow direction, hierarchy, value and
  unit can be traced back to the source. Extracts entities and relationships
  before drawing; never invents gene names, concentrations, time points or
  units; maps legend/colors to data one-to-one; keeps editable text and
  separable layers; runs export checks before returning.
---

# Scientific Diagram (editable relationship schematics)

Turn source material into a **traceable, editable, export-ready** diagram. The
three things that make a scientific diagram "correct" are, in priority order:

1. **Traceable (可溯源)** — every entity, relationship, arrow direction,
   hierarchy level, number and unit on the figure has a source citation (page,
   quote, field or table cell).
2. **Consistent (映射一致)** — legend items, colors and markers match the data
   categories one-to-one; changing a value in the spec re-renders the figure.
3. **Editable + exportable (可编辑可导出)** — deliver a layered SVG (text
   selectable, groups separable) **and** PNG (≥300 dpi) **and** PDF (vector,
   fonts embedded) that meet the target size.

This task covers **relationship / mechanism / flow / concept schematics and
simple data-driven charts**. It does NOT cover statistical computation, poster
art, illustration, or paper writing.

## 0. Read the contract first

1. Read `/input/case.json`: extract `task`/`instructions`, the material path(s),
   `constraints` (figure size, target journal/template, language, subfigures),
   and `output_contract` (authoritative `result.json` field names).
2. Read `/input/task.md` if present.
3. Read `environment/resources.yaml` if present — it names the installed tools
   (scientific-python, office-renderer, browser-automation, font-discovery,
   pdf-text-tool, latex-compiler, …). Use those names.
4. Record `case_id` from `/input/case.json`; it must appear in `result.json`.

Resolve material paths relative to the runtime. If a file is missing, report it
in `status` and continue with what exists. Never assume content from a filename
or domain label.

## 1. Read the source material

- Text/table/sketch: read it directly (CSV, JSON, Markdown, text).
- PDF: extract text with coordinates and render pages; OCR scanned pages.
- A "sketch" input (rough drawing) is read for its **entities and intended
  relations**, not copied verbatim; every element you keep still needs a source.

## 2. Extract entities, relationships, data (before any drawing)

Produce a **drawing spec** (JSON; schema in
`references/drawing-spec-schema.md`) — this is the traceable source of truth
and drives the figure:

- `entities[]` — each node: `id`, `label`, `role`, `source` (page/quote/field),
  `confidence` (`certain`/`uncertain`), optional `fill`/`shape`/coordinates.
- `edges[]` — each relation: `from`, `to`, `type` (see
  `references/relationship-grammar.md`), `directed`, `label`, `source`,
  `confidence`.
- `groups[]` — containment/hierarchy boxes with their `members`.
- `legend` — items mapped one-to-one to data categories.
- `chart` (for a data-driven bar chart) — `categories`, `series` (each with
  `label`, `color`, `values`, `source`), `x_label`, `y_label` (with unit).
  Values are plotted as given; no statistical computation is performed.
- `page.panel_label` — subfigure id (e.g. "A", "B") rendered top-left.

**Extraction rules (the failure modes this Skill exists to prevent):**

- Do not invent: no gene/protein names, concentrations, time points, or units
  that are not in the material. A missing value is `null` + `confidence:
  uncertain`, not a guessed number.
- Preserve **direction**: `A activates B` ⇒ arrow A→B, never B→A. `A is
  inhibited by B` ⇒ B ⊣ A.
- Preserve **hierarchy**: containment/`part_of` ⇒ nesting (a group box), never a
  side-by-side arrow. "consists of / includes / part of" are containment.
- Preserve **level depth**: keep upstream/downstream order; do not flatten a
  causal chain into a star.
- If the material is **contradictory or ambiguous**, record it in the spec's
  `notes` and in `uncertainty`; choose the most defensible reading and mark it
  `confidence: uncertain`.

Every entity and edge MUST carry a non-empty `source` (or an explicit
"not_reported" marker). This is what makes the figure independently verifiable.

## 3. Verify the spec before drawing

- Count check: entities/edges in the spec vs those stated in the material.
- Hallucination check: any label that is not a substring/normalized form of the
  material → flag it.
- Direction/hierarchy check: re-read each edge sentence; confirm the arrow.
- Legend↔data check: number of legend items == number of data categories;
  colors assigned from a fixed palette, not ad hoc.

## 4. Generate (editable SVG + exports)

Run the bundled helper (it reads the spec and writes SVG + PNG + PDF + a
manifest with renderer and export checks):

```bash
python3 /skills/weekly-skill/scripts/make_diagram.py spec.json \
  --out-dir /app/work/diagram --name figure03
```

Locate the skill directory containing this `SKILL.md` (commonly
`/skills/weekly-skill`; confirm with `ls`) and use that absolute path. The
helper has no third-party dependencies to build the SVG; it reads the spec and,
depending on whether `entities` or `chart` is present, writes either a layered
**relationship schematic** or a **grouped bar chart** (axes + units + value
labels + legend), then exports PNG/PDF through the first available renderer
(cairosvg → rsvg-convert → inkscape → chromium → libreoffice → ImageMagick)
with a matplotlib fallback. It also runs **layout checks** (entity overlap /
out-of-canvas) and export checks, and writes `.spec.json` + `.manifest.json`
for regeneration and audit. If no renderer exists it still delivers the
editable SVG and reports export as failed honestly.

If the case asks to **edit an existing diagram**, do NOT redraw from scratch:
re-read the source, build the current spec, apply **only** the requested edits,
keep unchanged elements and their `source` intact, and record each edit in the
`change_record` (source-preserving edit).

## 5. Verify the figure (核得回)

Run `references/export-checklist.md` before writing the answer:

1. **Traceability** — every SVG element carries `data-source`; re-open the
   manifest and confirm each entity/edge/legend item has a source.
2. **Legend/color/axis vs data** — one-to-one; re-check counts and values.
3. **Visual** — view the rendered PNG: no overlaps, no missing arrowheads, no
   crossed guide lines, no text overflowing its box, T-bars on inhibition, no
   wrong direction. Fix and re-render.
4. **Export** — PNG ≥300 dpi at the target mm size; PDF text selectable
   (`pdftotext` shows the labels); fonts cover Latin/Greek/CJK
   (`fc-list :lang=zh`); size matches the target.
5. **Honesty** — mark `uncertain` elements; list `not_reported` items; record
   all fixes in `change_record`.

## 6. Produce result.json

Write `/app/output/result.json` with:

1. `case_id`.
2. Every field named in `output_contract` (verbatim names); if absent use the
   schema conventions in `references/drawing-spec-schema.md`.
3. `status` — `success | partial | failed | blocked` (+ one-line
   `status_reason` when not success).
4. `sources` — entity/edge/data → source citations (page/quote/field).
5. `uncertainty` — `{item, level, reason}` for uncertain / not-reported items.
6. `change_record` — extraction fixes, layout fixes, edits applied.

Copy the editable files to `/app/output/`: the layered SVG (editable source),
the PNG (raster preview), the PDF (vector export), and the spec JSON
(regenerate/audit). Keep them inspectable, not just a summary.

**Save partial results early.** If budget runs out, ship the honest partial with
`status: partial` and a note on what remains.

## 7. Budget discipline (64 requests / 900 s)

- Spend requests on: read material (1–2), build+verify spec (1–2), generate (1),
  visual check + fixes (1–2).
- Reuse the spec for edits and re-renders; never re-extract the whole material
  for a one-label change.

## 8. Failure handling (do not fabricate)

- Missing material/file → `status: blocked`, name the expected path.
- No renderer → still deliver the editable SVG; report PNG/PDF as failed with
  the reason.
- Missing CJK font → try `fc-list :lang=zh`; if none, set `page.font_family` to
  an available family and re-render; report the substitution.
- Contradictory material → keep the conflict, mark `uncertain`, and prefer the
  reading the source states most directly.
- Data/legend mismatch → fix the spec (the data is the source of truth), not the
  figure, then re-render.

## References

- `references/drawing-spec-schema.md` — the drawing-spec JSON schema and field
  rules (the traceable source of truth).
- `references/relationship-grammar.md` — relationship type → visual grammar
  (arrow / T-bar / nesting / sequence).
- `references/export-checklist.md` — the self-check list before returning.
- `scripts/make_diagram.py` — spec → layered SVG + PNG/PDF export + checks.
- `examples/example.md` — a minimal, clearly-illustrative input/output example.

Use absolute paths (they live next to this `SKILL.md`).
