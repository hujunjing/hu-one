# Edit, figure-insertion and iteration rules

## Content editing (direction 2)

- Edit only the slides the instruction names; leave every other slide and the
  slide master/layout/theme byte-identical (in-place edit, `edit_deck.py`).
- `replace` / `notes_replace` are **exact-string** replacements inside a text run,
  written as a list of objects `[{"find": "旧文本", "replace": "新文本"}]` (not a
  mapping). Copy the current string verbatim from `read_deck.py` output so it
  matches; if the string is split across runs, replace the whole run.
- Keep terminology, symbols and units identical to the paper. "换受众" changes
  wording and depth, not the facts, numbers, symbols or figure references.
- Compress: cut supporting detail, keep the claim and the evidence pointer.
  Expand: add only material the paper supports, with a new `source`.
- Every edit gets a `change_record` entry `{target, before, after, source,
  reason}`. If an edit string is `not_found` in `edit-log.json`, find the real
  current string with `read_deck.py` and retry — never leave a failed edit
  silently in place.

## Figure insertion (direction 3)

- Raster figures (PNG/JPG/rendered-PDF page) → **cite the original**: set
  `figure.path` (generate) or `insert_figure.path` (edit); do not redraw.
- Rebuild from a data table only when the case asks; keep axis labels, units,
  legend and figure numbering unchanged, and record the redraw in
  `change_record` with `reason`.
- Image-only formula / unreadable bitmap / missing figure → report in
  `uncertainty`; never fabricate a curve, value or caption.
- `figure.ref` keeps the paper's own number (`Fig.2` / `Table 1`); the caption
  is the paper's caption, not a new summary.

## Iteration and versioning (direction 4)

- Each round bumps `version` (1, 2, 3…). Keep the previous PPTX (e.g.
  `--name deck.v1`, `--name deck.v2`); do not overwrite the delivered version.
- `change_record` lists **what changed, before/after, source, and why** for every
  round; unchanged pages keep their original source.
- Roll back by re-applying an earlier edit spec / spec, or by restoring the
  earlier `deck.vN.pptx`. A `read_deck.py` diff of two versions is the page-level
  evidence for the change log.
