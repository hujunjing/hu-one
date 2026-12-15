---
name: academic-ppt-format-adapt
description: >-
  Apply a given academic PPT template to organize a research paper/material into
  an editable presentation whose master/layout/placeholder inheritance, theme
  fonts and theme colors are REALLY preserved (not rebuilt from a blank master).
  Inspects the template's master/layout/placeholder/font/color structure, writes
  each page into the correct layout with a page-level evidence map, enforces a
  fixed text-box/font-size/spacing ladder (overflow detection, long titles,
  multi-figure, cross-page consistency), adapts figures by aspect-preserving
  scaling with figure-number consistency, and validates batch consistency plus
  PPTX->PDF/PNG export (font fallback, image loss, notes). Runs with
  zero-dependency Python helpers (LibreOffice for preview); supports in-place
  editing of a starting deck. Use when the task is to make a paper fit a given
  template and stay re-runnable and page-checkable.
---

# Academic PPT — Template & Format Adaptation — Skill Protocol

Turn source material into an editable deck that **truly inherits the given
template** and stays re-checkable page by page. Success is judged by three
things: the master/layout/placeholder inheritance is checkable, the page content
matches the source paper/figure, and the whole deck's layout + export can be
re-run and verified by someone else.

## 1. Read the contract FIRST (hard first step)

Read `/input/case.json` and `/input/task.md`. Record verbatim:
- `case_id`;
- **every field of `output_contract`** — these MUST appear in `result.json`
  verbatim (same names/types, no omission/renaming). Missing/ambiguous fields go
  to `uncertainty`, never guessed;
- material path(s) and fixed constraints: audience/time/page count, and **whether
  a template `.pptx` and/or a starting deck `.pptx` is provided** — both are
  separate: a template supplies master/layout/theme, a starting deck supplies
  content to adapt.

## 2. Choose the mode

- **GENERATE** — only source material (paper/figures) is given: go to step 3.
- **EDIT** — a starting deck is given: read it (`read_deck.py`) and edit in place
  so the master and untouched pages stay byte-identical (step 8).

## 3. Inspect the template BEFORE building pages

If a template `.pptx` is given, run `scripts/read_template.py <template>` and use
its profile: slide size, `majorFont`/`minorFont` (latin+ea), `dk1/lt1/accent1..6`,
and each layout's placeholder slots (`{type: {x,y,w,h}}`). The deck generation
copies the template's master/layout/theme/media **verbatim** and each slide
references the right layout, so the inheritance is real. Rules and per-field
tables: `references/template-rules.md`.

If no template is given, say so in `change_record` and use the built-in 16:9
master (still state "no template supplied").

## 4. Plan: goal + audience + time + page budget

Write down `goal`, `audience {type, prior, concerns[]}`, `time_min`, `max_slides`.
For each candidate content item decide **上页 / 进备注 / 删除** and record the
reason. This drives the page count and density.

## 5. Extract the narrative line

`problem` (1 slide) → `method` (1–2, main steps) → `results` (2–4, one claim each,
each backed by a figure/table number) → `conclusion + limitations` (1). One claim
per slide; 3–5 bullets max. Every claim/bullet traces to a sentence/figure/table
in the paper; every number/unit and figure number is copied verbatim. Red line:
**never copy the examples** in this skill (`references/deck-spec-schema.md`,
`examples/example.md`) — they are placeholder syntax; every title/claim/number/
figure reference must come from the actual case material with its source location.

## 6. Build the deck spec

Minimal skeleton (`references/deck-spec-schema.md` for full fields):

```json
{
  "case_id": "<verbatim>", "version": 1,
  "goal": "…", "audience": {"type": "…", "prior": "…", "concerns": ["…"]},
  "time_min": 15, "max_slides": 12,
  "template": {"size": "16:9", "footer": "会议/单位"},
  "deck_title": "…",
  "slides": [
    {"kind": "title", "title": "…", "subtitle": "作者·期刊·年份",
     "notes": "开场一句话", "source": "论文标题页"},
    {"kind": "content", "title": "研究问题", "claim": "一句话主张", "evidence": "强",
     "bullets": [{"text": "…", "level": 0, "figure_ref": "Fig.2", "source": "§1"}],
     "notes": "讲解备注（不重复页面文字）", "source": "§1"},
    {"kind": "figure", "title": "核心结果", "claim": "…", "evidence": "中",
     "figure": {"ref": "Fig.2", "caption": "…", "path": "fig2.png", "source": "§3 Fig.2"},
     "notes": "讲这张图强调什么", "source": "§3"},
    {"kind": "conclusion", "title": "结论与局限", "claim": "…", "evidence": "强",
     "bullets": [{"text": "…", "source": "§5"}], "notes": "收尾", "source": "§5"}
  ],
  "qna": [], "change_record": []
}
```

Format discipline (this challenge's core):
- **template**: if a template is given, pass it with `--template`; do NOT hand-fill
  `font`/colors to override the theme (`references/template-rules.md`);
- **layout constraints**: title ≤60 chars, bullet ≤160 chars (script warns on
  overflow); fix by splitting/shortening, never by shrinking to unreadable size
  (`references/layout-rules.md`);
- **fonts/colors**: title=majorFont/accent1, claim=minorFont/accent2, body=
  minorFont/dk1; record CJK font fallback honestly (`references/font-color-rules.md`);
- **figures**: aspect-preserving (no stretch), `ref`/`caption` copied verbatim and
  matching the in-text `figure_ref` (`references/figure-fit-rules.md`);
- **batch consistency**: footer/page-number/title-position/sizes identical across
  all content pages; apply to the WHOLE deck, then validate integrity + export
  (`references/batch-rules.md`).

## 7. Verify BEFORE rendering

- narrative order serves the audience/time; each 上页/进备注/删除 has a reason;
- each claim/bullet maps to a sentence; numbers/units/figure refs verbatim;
- `evidence` (强/中/弱) matches the wording; notes never repeat page text;
- slide count ≤ `max_slides`; template/font/color/figure decisions follow the
  five rule files above.

## 8. Generate or edit

**GENERATE (with template)**:

```bash
SKILL_DIR=/skills/weekly-skill
[ -f "$SKILL_DIR/scripts/make_deck.py" ] || SKILL_DIR=$(dirname "$(find / -name make_deck.py -path '*scripts*' 2>/dev/null | head -1)")
python3 "$SKILL_DIR/scripts/make_deck.py" /app/work/deck.json \
  --out-dir /app/output --name deck --template /input/<template>.pptx
```

Without a template, drop `--template`. The helper is **pure stdlib**: writes an
editable `.pptx` that inherits the template master/layout/theme (real `<p:ph>`
placeholder references + theme fonts/colors), renders a PDF preview + PNG
thumbnail via LibreOffice, and writes `deck.spec.json`, `deck.evidence-map.json`
(page → claim/bullets/figure → source + reverse `source_index`),
`deck.change-log.json`, `deck.manifest.json`.

**EDIT** — read the starting deck, then edit in place (preserves the master):

```bash
python3 "$SKILL_DIR/scripts/read_deck.py" /input/<starting>.pptx --out /app/work/start_summary.json
# write /app/work/edit.json: {"version":2,"edits":[{"slide":1,
#   "replace":[{"find":"旧文本","replace":"新文本"}],
#   "notes_replace":[{"find":"旧备注","replace":"新备注"}],
#   "insert_figure":{"path":"fig2.png"}}],"change_record":[...]}
python3 "$SKILL_DIR/scripts/edit_deck.py" /input/<starting>.pptx /app/work/edit.json \
  --out-dir /app/output --name deck
```

`edit_deck.py` copies the deck, applies exact text replacement on slides/notes and
per-slide figure insertion, renders PDF/PNG, and writes `deck.edit-log.json`
(`applied`/`not_found` per edit). Rules: `references/edit-rules.md`.

## 9. Verify the deck (template + format + export)

- `manifest.json` `validation_warnings` (or `edit-log.json` `status`): fix or record
  each honestly;
- **template inheritance**: `read_template.py` on the output still lists the
  template's layouts; each `slideN.xml.rels` points at `../slideLayouts/slideLayoutM`;
  `a:rPr` latin typeface and `srgbClr` come from the theme (not default Arial);
- **format**: footer/page-number/title positions and the size ladder consistent
  across content pages; no overflowing/lost text; CJK renders (no □ tofu);
- **export**: `pdftotext deck.pdf -` shows the slides; `pdffonts deck.pdf` records
  any font fallback; images present in PDF; `zipfile.testzip()` passes;
- `deck.pptx` opens in LibreOffice/PowerPoint; text boxes + notes editable.

## 10. Write result.json

```json
{
  "case_id": "<verbatim>",
  "status": "success|partial|failed", "status_reason": "…",
  "<output_contract field 1>": "…", "<output_contract field 2>": "…",
  "result": {
    "deck": {"pptx": "deck.pptx", "pdf": "deck.pdf", "png": "preview-1.png"},
    "evidence_map": "deck.evidence-map.json", "manifest": "deck.manifest.json",
    "spec": "deck.spec.json", "edit_log": "deck.edit-log.json"
  },
  "sources": [{"path": "deck.evidence-map.json", "note": "每页→论文图/表/章节 + 来源"}],
  "uncertainty": [], "change_record": []
}
```

Copy **every** `output_contract` field verbatim; `result`/`sources`/`uncertainty`/
`change_record` are defensive additions. `change_record` uses
`{target, before, after, source, reason}`. `status` is `success` only if the
template is really applied, the narrative is complete, evidence is mapped, and the
editable PPTX + PDF preview were produced.

## 11. Budget and honesty

Budget 64 requests / 900 s. Save spec + PPTX early, improve incrementally. Missing
figure, image-only formula, missing template/font/layout placeholder, encrypted
PDF, exceeding page limit, an edit string `not_found`: report in `status`/
`status_reason`/`uncertainty`/`change_record`; never fabricate a number, unit,
figure reference, method name, evidence strength, font or conclusion.
