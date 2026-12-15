---
name: academic-talk-organize
description: >-
  Organize a research paper or material into an academic talk that fits a fixed
  audience, duration and page budget. Maps the report goal, audience prior
  knowledge/concerns and time limit to content selection (background depth,
  terminology scope, evidence depth, conclusion strength), builds one page per
  claim with an evidence-strength label, keeps a page-level figure/table/section
  source for every page, and prepares anticipated Q&A (answer points + backup
  pages) before rendering an editable PPTX + PDF/PNG preview + evidence map.
  Supports in-place editing of a starting deck and versioned iteration via
  zero-dependency Python helpers (LibreOffice for preview). Use when the task is
  to turn existing material into a speakable, audience- and time-appropriate
  academic presentation whose every claim is traceable and whose selection
  decisions can be re-checked.
---

# Academic Talk — Organize by Audience & Duration — Skill Protocol

Turn source material into a **speakable, audience- and time-appropriate** deck:
not a paragraph cut-up, and not the paper's section order. Follow this order.

## 1. Read the contract FIRST (hard first step)

Read `/input/case.json` and `/input/task.md`. Record verbatim:
- `case_id`;
- **every field of `output_contract`** — these MUST appear in `result.json`
  verbatim (same names, same types, no omission, no renaming). Missing/ambiguous
  fields go to `uncertainty`, never guessed;
- material path(s) and the fixed constraints: **audience, talk duration,
  page/slide count**, target template / slide size, required sections, and —
  whether a **starting deck (`.pptx`)** is provided for an edit/adapt task.

## 2. Choose the mode

- **GENERATE** — only source material is given: go to step 3.
- **EDIT** — a starting deck is given: read it (`read_deck.py`, step 7) and edit
  in place so the slide master and untouched pages stay byte-identical.

## 3. Plan: goal + audience + duration BEFORE building pages

Write the three drivers down first (they are script-validated fields):

- `goal` — what this talk must achieve (e.g. "让评委认可方法新颖性"). It sets the
  conclusion strength and what to emphasize;
- `audience` — `{type, prior, concerns[]}`. It sets the background proportion,
  terminology depth and evidence depth;
- `time_min` + `max_slides` — it sets the page count and per-page density.

Then decide, for each candidate content item, **上页 / 进备注 / 删除**, and record
the reason in that page's `notes` or `change_record`. Rules and per-field decision
tables: `references/audience-duration-rules.md`.

## 4. Extract the narrative line (serving the audience, not the table of contents)

Build the five-part skeleton:
- **problem** (1 slide) → **method** (1–2 slides, main steps only) → **results**
  (2–4 slides, one claim each, each backed by a figure/table number) → **conclusion
  + limitations** (1 slide).

Every claim traces to a sentence/figure/table in the paper; every `figure_ref`
keeps the paper's own number; every number/unit is copied verbatim. See
`references/narrative-rules.md`.

**Red line — never copy the examples** in this skill (`references/
deck-spec-schema.md` and `examples/example.md` are placeholder syntax). Every
slide title, claim, bullet, number, figure reference and note must come from the
**actual case material** and carry its source location.

## 5. Build the deck spec

Start from this **minimal skeleton** and fill it from the material (only add
fields you need):

```json
{
  "case_id": "<from case.json>",
  "version": 1,
  "goal": "<报告目标>",
  "audience": {"type": "…", "prior": "…", "concerns": ["…"]},
  "time_min": 15, "max_slides": 12,
  "template": {"size": "16:9", "font": "Arial", "footer": "会议/单位"},
  "deck_title": "<论文标题>",
  "slides": [
    {"kind": "title", "title": "…", "subtitle": "作者·期刊·年份",
     "notes": "开场一句话：问题+贡献", "source": "论文标题页"},
    {"kind": "section", "title": "研究问题", "notes": "过渡语", "source": "§1"},
    {"kind": "content", "title": "研究背景与问题",
     "claim": "一句话主张", "evidence": "强",
     "bullets": [{"text": "…", "level": 0, "figure_ref": "Fig.2", "source": "§1 第2段"}],
     "notes": "讲解备注（不重复页面文字）", "source": "§1"},
    {"kind": "figure", "title": "核心结果", "claim": "…", "evidence": "中",
     "figure": {"ref": "Fig.2", "caption": "…", "path": "fig2.png", "source": "§3 Fig.2"},
     "notes": "讲这张图强调什么", "source": "§3"},
    {"kind": "conclusion", "title": "结论与局限", "claim": "…", "evidence": "强",
     "bullets": [{"text": "结论…", "source": "§5"}, {"text": "局限…", "source": "§5"}],
     "notes": "收尾+主动说局限", "source": "§5"},
    {"kind": "backup", "title": "对照设计细节", "claim": "…", "evidence": "强",
     "bullets": [{"text": "…", "source": "§3"}], "notes": "被追问时翻到这页", "source": "§3"}
  ],
  "qna": [
    {"question": "对照为何选X？", "answer_point": "一句话口径",
     "cite_slide": 5, "source": "§3 对照设计"}
  ],
  "change_record": []
}
```

Full fields: `references/deck-spec-schema.md`. Discipline:
- **one claim per slide**; 3–5 bullets max (`references/slide-rules.md`);
- **`evidence` ∈ 强/中/弱** on every claim-bearing slide; conclusion strength must
  match evidence strength (`references/qna-rules.md`);
- **`qna`** anticipates mechanism/data/control/limitation questions, each with an
  answer point + `cite_slide` + `source`; make `backup` pages for likely follow-ups;
- every `figure_ref` keeps the paper's number and unit/caption unchanged
  (`references/evidence-rules.md`);
- every `notes` explains transition/emphasis/backup and **must not repeat the page
  text**;
- `template` carries size/font/footer — never overwrite the given template rules.

## 6. Verify BEFORE rendering (sentence-level traceback)

- the narrative order serves the **specified audience and duration** (not section
  order); each 上页/进备注/删除 decision has a recorded reason;
- **each slide's claim and each bullet** maps to a sentence in the paper; if no
  sentence supports it, drop it or move it to `uncertainty`;
- **each number/unit** copied verbatim; **each figure/table reference** matches the
  paper's own number;
- **`evidence` matches the wording**: a `弱` item is not phrased as "证明/确定";
- notes never repeat page text; slide count ≤ `max_slides`.

## 7. Generate or edit

**GENERATE** — write `deck.json` to `/app/work`, then run:

```bash
SKILL_DIR=/skills/weekly-skill
[ -f "$SKILL_DIR/scripts/make_deck.py" ] || SKILL_DIR=$(dirname "$(find / -name make_deck.py -path '*scripts*' 2>/dev/null | head -1)")
python3 "$SKILL_DIR/scripts/make_deck.py" /app/work/deck.json \
  --out-dir /app/output --name deck
```

The helper is **pure stdlib** (no pip): writes a valid editable `.pptx` (real text
boxes + speaker notes + footer + page number + evidence tag + backup marker,
16:9/4:3/16:10), renders a **PDF preview + PNG thumbnail** with LibreOffice, and
writes `deck.spec.json`, `deck.evidence-map.json` (page → claim/bullets/figure →
source + `goal`/`audience`/`qna` + reverse `source_index`), `deck.change-log.json`
and `deck.manifest.json`.

**EDIT** — read the starting deck, then edit in place (preserves the master):

```bash
python3 "$SKILL_DIR/scripts/read_deck.py" /input/<starting>.pptx --out /app/work/start_summary.json
# write /app/work/edit.json with {"version":2,"edits":[{slide,replace/notes_replace/insert_figure}],"change_record":[...]}
python3 "$SKILL_DIR/scripts/edit_deck.py" /input/<starting>.pptx /app/work/edit.json \
  --out-dir /app/output --name deck
```

`edit_deck.py` copies the deck and applies exact text replacement on slides/notes
and per-slide figure insertion, then renders the PDF/PNG preview and writes
`deck.edit-log.json` (`applied`/`not_found` per edit). Iteration rules and
versioning: `references/edit-rules.md`.

## 8. Verify the deck

- read `manifest.json` `validation_warnings` (or `edit-log.json` `status`); fix or
  record each honestly;
- open the PDF: title slide, section dividers, one claim per content slide, footer
  + page number, `[证据：…]` tags, `备用 ·` markers, no overflowing/lost text, CJK
  renders (no □ tofu);
- `pdftotext deck.pdf -` shows the slides, footer and page numbers;
- confirm `deck.pptx` opens in LibreOffice/PowerPoint and the text boxes + notes are
  editable; the edited deck's untouched pages still match the starting deck.

## 9. Write result.json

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
  "sources": [{"path": "deck.evidence-map.json", "note": "每页→论文图/表/章节/页码 + qna"}],
  "uncertainty": [],
  "change_record": []
}
```

Copy **every** `output_contract` field verbatim; the `result`/`sources`/
`uncertainty`/`change_record` fields are defensive additions. `change_record`
uses `{target, before, after, source, reason}`. `status` is `success` only if the
narrative line is complete, evidence is mapped, Q&A is prepared, and the editable
PPTX + PDF preview were produced.

## 10. Budget and honesty

Budget 64 requests / 900 s. Save the spec + PPTX early, improve incrementally.
Missing figure, image-only formula, encrypted PDF, missing template/font,
exceeding page limit, an edit string `not_found`: report honestly in `status`/
`status_reason`/`uncertainty`; never fabricate a number, unit, figure reference,
method name, evidence strength or conclusion.
