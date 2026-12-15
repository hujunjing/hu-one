# academic-talk-organize — 按听众与时长组织学术汇报

把论文/研究材料组织成符合固定听众、时长、页数约束的可讲学术汇报，保留页级证据映射，
并做好问答准备。纯 Python 标准库，零第三方依赖。

## 脚本

| 脚本 | 输入 → 输出 | 用途 |
|-|-|-|
| `scripts/make_deck.py` | `deck.json` → `.pptx` + PDF/PNG + 证据映射 + change-log + manifest | 从材料生成汇报 |
| `scripts/read_deck.py` | `.pptx` → `summary.json` | 编辑前理解起始 deck |
| `scripts/edit_deck.py` | 起始 `.pptx` + `edit.json` → 原位改 `.pptx` + edit-log | 编辑/迭代 |

## 快速开始

```bash
# 生成（spec 含 goal/audience/time_min/qna/evidence）
python3 scripts/make_deck.py deck.json --out-dir out --name deck
# 读取
python3 scripts/read_deck.py start.pptx --out summary.json
# 编辑（原位，保母版）
python3 scripts/edit_deck.py start.pptx edit.json --out-dir out --name deck
```

渲染预览依赖 LibreOffice（`libreoffice`/`soffice`）与 `pdftotext`/`pdftoppm`；无
LibreOffice 时脚本仍产出 PPTX，仅跳过预览并如实记录。

## 规则文档

- `references/audience-duration-rules.md` — 报告目标/听众/时长 → 内容取舍决策表。
- `references/qna-rules.md` — 证据强度标注 + 问答准备。
- `references/narrative-rules.md` / `slide-rules.md` / `evidence-rules.md` /
  `export-checklist.md` / `deck-spec-schema.md` / `edit-rules.md`。

## 确定性

同一 spec/edit 两次运行，`.pptx` 与 evidence-map/edit-log 逐字节一致（固定 zip 时间戳），
便于评审复跑比对。
