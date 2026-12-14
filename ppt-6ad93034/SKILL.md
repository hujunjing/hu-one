---
name: academic-ppt-edit
description: >-
  Generate and edit academic presentation slides (PPTX) from a research paper or
  material. Extracts the narrative line (problem -> method -> results ->
  conclusion -> limitations), plans one page per claim, keeps a page-level
  figure/table/section source for every slide, and delivers an editable deck with
  speaker notes, PDF/PNG preview and an evidence map. When a starting deck is
  given, it reads the deck, applies content edits (compress / expand / audience /
  language / figure insertion) IN PLACE so the slide master and untouched pages
  stay intact, and records a versioned change log for rollback. Use when the task
  asks to produce or adapt an academic presentation whose slides, citations,
  edits and export must be traceable, editable and reproducible.
---

# Academic PPT — Generate & Edit — Skill Protocol

Produce or adapt an academic slide deck that is **narrative-ordered,
evidence-mapped, editable, and iterable**. Follow this order.

## 1. Read the contract FIRST (hard first step)

Read `/input/case.json` and `/input/task.md`. Record verbatim:
- `case_id`;
- **every field of `output_contract`** — these MUST appear in `result.json`
  verbatim (same names, same types, no omission, no renaming). Missing/ambiguous
  fields go to `uncertainty`, never guessed;
- material path(s) and constraints: audience, time, page/slide limit, required
  sections, target template / slide size, and — critically — **whether a
  starting deck (`.pptx`) is provided** for an edit/adapt task.

## 2. Choose the mode

- **GENERATE** — only a paper/material is given: go to step 3.
- **EDIT** — a starting deck is given (a `.pptx` path in the case, or a template
  deck the case says to adapt): read it first (step 6), then edit in place.

Do not regenerate a deck from scratch when the case asks to adapt an existing
one: in-place editing keeps the slide master, layouts, fonts and untouched pages
byte-identical, which is what "改一页不要改坏母版" scores on.

## 3. Read the material and extract the narrative line

Build a **narrative skeleton**, not a paragraph cut-up:
- **problem** (1 slide) → **method** (1–2 slides, main steps only) → **results**
  (2–4 slides, one claim each, backed by figure/table numbers) → **conclusion +
  limitations** (1 slide).

Distinguish **main conclusion** (slides) from **supporting detail** (speaker
notes or dropped). See `references/narrative-rules.md`.

**Red line — never copy the examples** in this skill (`references/
deck-spec-schema.md` and `examples/example.md` are placeholder syntax). Every
slide title, claim, bullet, number, figure reference and note must come from the
**actual case material** and carry its source location.

## 4. Build the deck spec

Start from this **minimal skeleton** and fill it from the material (do not write
from scratch; only add fields you need):

```json
{
  "case_id": "<from case.json>",
  "version": 1,
  "template": {"size": "16:9", "font": "Arial", "footer": "会议/单位"},
  "deck_title": "<论文标题>",
  "audience": "…", "time_min": 15, "max_slides": 12,
  "slides": [
    {"kind": "title", "title": "…", "subtitle": "作者·期刊·年份",
     "notes": "开场一句话：问题+贡献", "source": "论文标题页"},
    {"kind": "section", "title": "研究问题", "notes": "过渡语", "source": "§1"},
    {"kind": "content", "title": "研究背景与问题",
     "claim": "一句话主张",
     "bullets": [{"text": "…", "level": 0, "figure_ref": "Fig.2", "source": "§1 第2段"}],
     "notes": "讲解备注（不重复页面文字）", "source": "§1"},
    {"kind": "figure", "title": "核心结果", "claim": "…",
     "figure": {"ref": "Fig.2", "caption": "…", "path": "fig2.png", "source": "§3 Fig.2"},
     "notes": "讲这张图强调什么", "source": "§3"},
    {"kind": "conclusion", "title": "结论与局限",
     "bullets": [{"text": "结论…", "source": "§5"}, {"text": "局限…", "source": "§5"}],
     "notes": "收尾+主动说局限", "source": "§5"}
  ],
  "change_record": []
}
```

Full fields: `references/deck-spec-schema.md`. Discipline:
- **one claim per slide**; 3–5 bullets max per content slide
  (`references/slide-rules.md`);
- every `figure_ref` keeps the paper's number (`Fig.2` / `Table 1` / `Eq.3`) and
  unit/caption unchanged (`references/evidence-rules.md`);
- `figure.path` must be a **real extracted image** from the material; never a
  placeholder or an invented plot (`references/edit-rules.md`);
- every `notes` explains transition/emphasis/backup and **must not repeat the
  page text`;
- `template` carries size/font/footer — never overwrite the given template rules.

## 5. Verify BEFORE rendering (sentence-level traceback)

- the narrative line is problem→method→results→conclusion→limitations, in the
  paper's own order of contribution, not section order;
- **each slide's claim and each bullet** maps to a sentence in the paper; if no
  sentence supports it, drop it or move it to `uncertainty`;
- **each figure/table reference** matches the paper's own number, and the figure
  image is the paper's actual figure (not redrawn unless the case asks);
- **each number/unit** copied verbatim (no rounding, no rewriting);
- notes never repeat page text; slide count ≤ `max_slides`.

## 6. Generate (mode GENERATE)

Write `deck.json` to `/app/work`, then run the helper:

```bash
SKILL_DIR=/skills/weekly-skill
[ -f "$SKILL_DIR/scripts/make_deck.py" ] || SKILL_DIR=$(dirname "$(find / -name make_deck.py -path '*scripts*' 2>/dev/null | head -1)")
python3 "$SKILL_DIR/scripts/make_deck.py" /app/work/deck.json \
  --out-dir /app/output --name deck
```

The helper is **pure stdlib** (no pip): writes a valid editable `.pptx` (real
text boxes + speaker notes + footer + page number, 16:9 or 4:3), renders a
**PDF preview + PNG thumbnail** with LibreOffice, and writes `deck.spec.json`,
`deck.evidence-map.json` (slide → claim/bullets/figure → source + reverse
`source_index`), `deck.change-log.json` (version + change_record) and
`deck.manifest.json`.

## 7. Edit (mode EDIT) — read, edit in place, iterate

**7a. Read the starting deck:**

```bash
python3 "$SKILL_DIR/scripts/read_deck.py" /input/<starting>.pptx --out /app/work/start_summary.json
```

`start_summary.json` lists each slide's title / body paragraphs / notes /
`has_image` and the slide size. Use it to plan edits and to keep the audience /
language change consistent.

**7b. Write an edit spec** (only the slides you actually change), then apply:

```json
{
  "version": 2,
  "edits": [
    {"slide": 3, "replace": [{"find": "旧文字", "replace": "新文字"}]},
    {"slide": 4, "notes_replace": [{"find": "旧备注", "replace": "新备注"}]},
    {"slide": 5, "insert_figure": {"path": "fig2.png", "x_in": 7.0, "y_in": 1.5, "w_in": 5.5, "h_in": 4.0}}
  ],
  "change_record": [
    {"target": "第3页标题", "before": "旧文字", "after": "新文字",
     "source": "用户指令/论文§2", "reason": "换受众：术语改为同行可读"}
  ]
}
```

```bash
python3 "$SKILL_DIR/scripts/edit_deck.py" /input/<starting>.pptx /app/work/edit.json \
  --out-dir /app/output --name deck
```

`edit_deck.py` copies the deck and applies edits **in place**: exact text
replacement on slides and notes, and image insertion, while the slide master,
layouts, theme and all untouched slides stay byte-identical. It writes
`deck.edit-log.json` (what was applied, including `not_found` for any string it
could not locate — fix those). Then render the edited deck to PDF/PNG with
LibreOffice and verify (step 9). Full edit rules: `references/edit-rules.md`.

**7c. Iterate with versions.** Each round bumps `version`; keep the previous
`.pptx` (e.g. `--name deck.v1`, `--name deck.v2`), and write `change_record`
entries `{target, before, after, source, reason}` for **every** edit. To roll
back, re-apply the earlier edit spec / spec, or copy the earlier `deck.vN.pptx`
— never silently overwrite the delivered version. `read_deck.py` on two
versions is a cheap page-level diff for the change log.

## 8. Figure insertion — redraw vs cite

- If the paper provides a raster figure (PNG/JPG/PDF-rendered) → **cite the
  original image**: extract it and set `figure.path` / `insert_figure.path`; do
  not redraw it.
- If the case asks to **rebuild** a chart from a data table → redraw only the
  chart, keep the paper's axis labels, units, legend and numbering unchanged,
  and record in `change_record` what was redrawn and why.
- An image-only formula or a bitmap that cannot be read → say so in
  `uncertainty`, never invent the data. (`references/edit-rules.md`)

## 9. Verify the deck

- read `manifest.json` `validation_warnings` (GENERATE) or `edit-log.json`
  `applied` `status` fields (EDIT); fix or record each honestly;
- open the PDF: title slide, section dividers, one claim per content slide,
  footer + page number, no overflowing/lost text, CJK renders (no □ tofu);
- `pdftotext deck.pdf -` shows the slides, footer and page numbers;
- confirm `deck.pptx` opens in LibreOffice/PowerPoint and the text boxes + notes
  are editable; the edited deck's untouched pages still match the starting deck.

## 10. Write result.json

```json
{
  "case_id": "<verbatim>",
  "status": "success|partial|failed",
  "status_reason": "…",
  "<output_contract field 1>": "…",
  "<output_contract field 2>": "…",
  "result": {
    "deck": {"pptx": "deck.pptx", "pdf": "deck.pdf", "png": "preview-1.png"},
    "evidence_map": "deck.evidence-map.json",
    "edit_log": "deck.edit-log.json",
    "manifest": "deck.manifest.json", "spec": "deck.spec.json"
  },
  "sources": [{"path": "deck.evidence-map.json", "note": "每页→论文图/表/章节/页码"}],
  "uncertainty": [],
  "change_record": []
}
```

Copy **every** `output_contract` field verbatim; the `result`/`sources`/
`uncertainty`/`change_record` fields are defensive additions. `change_record`
uses `{target, before, after, source, reason}`; unchanged pages keep their
original source. `status` is `success` only if the narrative line is complete,
evidence is mapped, and the editable PPTX + PDF preview were produced.

## 11. Budget and honesty

Budget 64 requests / 900 s. Save the spec + PPTX early, improve incrementally.
Missing figure, image-only formula, encrypted PDF, missing template/font,
exceeding page limit, an edit string that is `not_found`: report honestly in
`status`/`status_reason`/`uncertainty`; never fabricate a number, unit, figure
reference, method name or conclusion.
