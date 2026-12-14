# Paper → Academic PPT — Agent Skill

A **Skill** that turns a research paper into a narrative-ordered, evidence-mapped,
editable academic slide deck (PPTX). It extracts the paper's own contribution
line (problem → method → results → conclusion → limitations), builds one slide
per claim with speaker notes that do not repeat the page text, keeps a
page-level figure/table/section source for every slide, and renders an editable
PPTX + PDF/PNG preview + evidence map.

## File layout

| Path | Purpose |
|---|---|
| `SKILL.md` | The Skill (frontmatter + full protocol). Installed under `/skills/weekly-skill`. |
| `scripts/make_deck.py` | deck spec JSON → editable PPTX (pure stdlib OOXML writer) + LibreOffice PDF/PNG preview + evidence map + manifest. No third-party deps. |
| `references/deck-spec-schema.md` | Deck spec schema and field rules. |
| `references/narrative-rules.md` | Narrative-line extraction (problem/method/result/conclusion/limitations). |
| `references/slide-rules.md` | Slide structure, information density, template/layout constraints. |
| `references/evidence-rules.md` | Figure/table citation, evidence mapping, speaker notes. |
| `references/export-checklist.md` | Pre-delivery self-check. |
| `examples/example.md` | Placeholder illustrative example (not a graded result). |
| `SUBMISSION.md` | Problem / method / expected effect. |

## Dependencies

`make_deck.py` needs only Python 3 (standard library) to write the PPTX.
Rendering a PDF/PNG preview uses LibreOffice (`soffice`/`libreoffice`) and
`pdftoppm`; both are provided by the runtime `office-renderer` tool. No pip
install is required.

## Run

```bash
python3 scripts/make_deck.py deck.json --out-dir out --name deck
```

Outputs: `deck.pptx` (editable, text boxes + speaker notes + footer + page
number), `deck.pdf` (LibreOffice preview), `preview-1.png`, `deck.spec.json`,
`deck.evidence-map.json` (slide → claim/bullets/figure → source + reverse
`source_index`), `deck.manifest.json` (validation warnings + render records).

Exit codes: `0` ok; `2` bad/missing spec.

## Scope and limits

- Covers paper → academic slide deck: narrative extraction, slide structure,
  figure/table citation, speaker notes, template/layout constraints, editable
  PPTX + PDF preview.
- Does **not** do paper close-reading/conclusion generation, figure
  design/aesthetics, or academic writing polish.
- Correctness depends on honest extraction (enforced by the Skill); the helper
  renders and validates. Missing material/software is reported, never
  fabricated.

## License

Freely reusable; no warranty. Runtime renderers and fonts belong to their
respective projects.
