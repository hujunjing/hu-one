# 学术 PPT 模板与格式适配（academic-ppt-format-adapt）

把论文/材料按**给定模板**组织成可编辑学术汇报：真正继承模板的母版/版式/占位符/主题字体色，
逐页保留证据映射，并校验版式约束、字体颜色、图表适配、批量一致性与导出渲染。

## 文件

- `SKILL.md` — 技能协议（运行时唯一入口，放 `/app/submission/SKILL.md`）
- `scripts/make_deck.py` — 生成可编辑 PPTX（支持 `--template` 套用模板母版/版式/主题）
- `scripts/read_template.py` — 读取模板的尺寸/字体/主题色/版式占位符
- `scripts/read_deck.py` — 读取现有 PPTX 结构（编辑任务）
- `scripts/edit_deck.py` — 原位编辑现有 deck（保留母版，文本替换 + 插图 + 渲染）
- `references/*.md` — 五方向规则（模板/版式/字体颜色/图表/批量）+ 证据映射 + 导出清单
- `examples/example.md` — 最小调用示例（占位，禁止照抄）

## 依赖

纯标准库（`zipfile` + 手写 OOXML），无 `python-pptx`；PDF/PNG 预览用系统 LibreOffice
（`/usr/bin/libreoffice`）与 `pdftotext`/`pdffonts`/`pdftoppm`。

## 用法

```bash
# 读模板
python3 scripts/read_template.py 模板.pptx --out template_profile.json

# 套模板生成（题面给了模板时）
python3 scripts/make_deck.py deck.json --out-dir out --name deck --template 模板.pptx

# 无模板（题面只给论文）
python3 scripts/make_deck.py deck.json --out-dir out --name deck

# 编辑已有 deck（原位，保留母版）
python3 scripts/read_deck.py 起始.pptx --out start.json
python3 scripts/edit_deck.py 起始.pptx edit.json --out-dir out --name deck
```

输入 `deck.json` 的字段见 `references/deck-spec-schema.md`；`deck.spec.json` 是规范化副本。
产物：`deck.pptx`、`deck.pdf`、`preview-1.png`、`deck.evidence-map.json`、
`deck.change-log.json`、`deck.manifest.json`（编辑任务另有 `deck.edit-log.json`）。
