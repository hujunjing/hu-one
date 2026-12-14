# academic-ppt-edit — 学术 PPT 生成与编辑

把论文/研究材料组织成结构清楚、证据可追溯、可编辑的学术汇报，并支持对已有 deck
原位编辑与多轮迭代。纯 Python 标准库，零第三方依赖。

## 脚本

| 脚本 | 输入 → 输出 | 用途 |
|-|-|-|
| `scripts/make_deck.py` | `deck.json` → `.pptx` + PDF/PNG + 证据映射 + change-log + manifest | 从论文生成 deck |
| `scripts/read_deck.py` | `.pptx` → `summary.json` | 编辑前理解起始 deck |
| `scripts/edit_deck.py` | 起始 `.pptx` + `edit.json` → 原位改 `.pptx` + edit-log | 内容编辑/插图/迭代 |

## 快速开始

```bash
# 生成
python3 scripts/make_deck.py deck.json --out-dir out --name deck
# 读取
python3 scripts/read_deck.py start.pptx --out summary.json
# 编辑（原位，保母版）
python3 scripts/edit_deck.py start.pptx edit.json --out-dir out --name deck
```

渲染预览依赖 LibreOffice（`libreoffice`/`soffice`）与 `pdftotext`/`pdftoppm`；
无 LibreOffice 时脚本仍产出 PPTX，仅跳过预览并如实记录。

## 文件

- `SKILL.md` — Agent 调用协议（生成/编辑/迭代/插图/导出）。
- `references/` — deck spec 字段、叙事/页面/证据/编辑迭代/导出规则。
- `examples/example.md` — 最小调用示例（占位，禁止复制）。
- `SUBMISSION.md` — 好任务/好作品/好效果说明。

## 确定性

同一 spec/edit 两次运行，`.pptx` 与 evidence-map/edit-log 逐字节一致（固定 zip 时间戳），
便于评审复跑比对。
