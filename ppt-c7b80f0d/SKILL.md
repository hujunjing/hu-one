---
name: paper-to-academic-ppt
description: >-
  Turn a research paper or research material into a structured, evidence-mapped,
  editable academic slide deck (PPTX). Extracts the narrative line
  (problem -> method -> results -> conclusion -> limitations), builds one
  slide per claim with speaker notes that do not repeat the page text, keeps a
  page-level figure/table/section source for every slide, and renders an
  editable PPTX + PDF/PNG preview + evidence map via a zero-dependency Python
  helper (LibreOffice for preview). Use when the task asks to convert a paper
  into an academic presentation whose slides, citations and export must be
  traceable and reproducible.
---

# Paper → Academic PPT — Skill Protocol

Convert a paper / research material into a **narrative-ordered, evidence-mapped,
editable slide deck**, not a paragraph cut-up. Follow this order.

## 1. Read the contract FIRST (hard first step)

Read `/input/case.json` and `/input/task.md`. Record verbatim:
- `case_id`;
- **every field of `output_contract`** — these MUST appear in `result.json`
  verbatim (same names, same types, no omission, no renaming). Missing/ambiguous
  fields go to `uncertainty`, never guessed;
- material path(s) and constraints: target template / slide size, audience,
  time, page/slide limit, required sections.

## 2. Read the material and extract the narrative line

Read the actual paper (PDF/text). Build a **narrative skeleton**, not a
paragraph cut-up:
- **problem** — what question/gap the paper addresses (1 slide);
- **method** — the core approach, high level (1–2 slides, only the main steps);
- **results** — the key evidence, one claim per slide, each backed by a
  figure/table number (2–4 slides);
- **conclusion + limitations** — what follows and what does not hold (1 slide).

Distinguish **main conclusion** (goes on slides) from **supporting detail**
(goes to speaker notes or is dropped). See `references/narrative-rules.md`.

**Red line — never copy the examples** in this skill (`references/
deck-spec-schema.md` and `examples/example.md` are placeholder syntax). Every
slide title, claim, bullet, number, figure reference and note must come from the
**actual case material** and carry its source location.

## 3. Build the deck spec

Start from this **minimal skeleton** and fill it from the material (do not write
from scratch; only add fields you need):

```json
{
  "case_id": "<from case.json>",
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
  ]
}
```

Full fields: `references/deck-spec-schema.md`. Discipline:
- **one claim per slide**; 3–5 bullets max per content slide; long sentences
  become short speakable phrases (`references/slide-rules.md`);
- every `figure_ref` keeps the paper's number (`Fig.2` / `Table 1` / `Eq.3`) and
  the unit/caption unchanged — do not renumber or rewrite numbers
  (`references/evidence-rules.md`);
- every `notes` explains transition / emphasis / backup evidence, and **must not
  repeat the page text** (`references/evidence-rules.md`);
- `template` carries size/font/footer/colors — never overwrite the given
  template's rules (`references/slide-rules.md`).

## 4. Verify before rendering (sentence-level traceback)

- the narrative line is problem→method→results→conclusion→limitations, in the
  paper's own order of contribution, not section order;
- **each slide's claim and each bullet** maps to a sentence in the paper; if no
  sentence supports it, drop it or move it to `uncertainty`;
- **each figure/table reference** matches the paper's own number and the text
  actually cites it (no "speaking about a figure that does not exist");
- **each number/unit** is copied verbatim from the paper (no rewriting);
- notes never repeat the page text;
- slide count ≤ `max_slides`; title + section + content + conclusion kinds are
  used where they belong.

## 5. Generate

Write `deck.json` to `/app/work`, then locate the helper and run it:

```bash
SKILL_DIR=/skills/weekly-skill
[ -f "$SKILL_DIR/scripts/make_deck.py" ] || SKILL_DIR=$(dirname "$(find / -name make_deck.py -path '*scripts*' 2>/dev/null | head -1)")
python3 "$SKILL_DIR/scripts/make_deck.py" /app/work/deck.json \
  --out-dir /app/output --name deck
```

The helper is **pure stdlib** (no pip): it writes a valid editable `.pptx` (real
text boxes + speaker notes + footer + page number, 16:9 or 4:3), then renders a
**PDF preview + PNG thumbnail** with LibreOffice and writes `deck.spec.json`,
`deck.evidence-map.json` (slide → claim/bullets/figure → source + reverse
`source_index`) and `deck.manifest.json` (validation warnings + render records).

## 6. Verify the deck

- read `manifest.json` `validation_warnings`; fix or record each honestly;
- open the PDF: title slide, section dividers, one claim per content slide,
  footer + page number, no overflowing/lost text, CJK renders (no □ tofu);
- `pdftotext deck.pdf -` shows the slides and the footer/page numbers;
- confirm `deck.pptx` opens in the target software (LibreOffice/PowerPoint) and
  the text boxes + notes are editable.

## 7. Write result.json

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
    "manifest": "deck.manifest.json", "spec": "deck.spec.json"
  },
  "sources": [{"path": "deck.evidence-map.json", "note": "每页→论文图/表/章节/页码"}],
  "uncertainty": [],
  "change_record": []
}
```

Copy **every** `output_contract` field verbatim; the `result`/`sources`/
`uncertainty`/`change_record` fields are defensive additions. `change_record`
records edits as `{"target", "before", "after", "source", "reason"}` (unchanged
pages keep their original source). `status` is `success` only if the narrative
line is complete, evidence is mapped, and the editable PPTX + PDF preview were
produced.

## 8. Budget and honesty

Budget 64 requests / 900 s. Save `deck.json` + PPTX early, improve
incrementally. Missing figure, image-only formula, encrypted PDF, missing
template/font, exceeding page limit: report honestly in `status`/
`status_reason`/`uncertainty`; never fabricate a number, unit, figure reference,
method name or conclusion.
