# Pathway spec schema

`make_pathway.py` 的输入是一个 JSON spec；它是唯一事实来源，`figureNN.spec.json`
是规范化副本。

## 完整示例

```json
{
  "case_id": "case-1",
  "page": {"width_mm": 174, "height_mm": 100, "dpi": 300, "panel_label": "A"},
  "entities": [
    {"id": "tnf",  "label": "TNF-α",  "kind": "ligand",   "x_mm": 8,  "y_mm": 8,  "source": "材料 §1"},
    {"id": "tnfr", "label": "TNFR1",  "kind": "receptor", "x_mm": 8,  "y_mm": 26, "source": "材料 §1"},
    {"id": "ikk",  "label": "IKK",    "kind": "complex",  "x_mm": 50, "y_mm": 26, "source": "材料 §2"},
    {"id": "il6",  "label": "IL6",    "kind": "gene",     "italic": true, "x_mm": 128, "y_mm": 82, "source": "材料 §3"}
  ],
  "edges": [
    {"from": "tnf",  "to": "tnfr", "type": "binding",         "source": "材料 §1"},
    {"from": "tnfr", "to": "ikk",  "type": "recruitment",     "source": "材料 §1"},
    {"from": "ikk",  "to": "nfkb", "type": "phosphorylation", "source": "材料 §2"},
    {"from": "soc",  "to": "ikk",  "type": "inhibition",      "source": "材料 §4"}
  ],
  "groups": [
    {"id": "ext", "label": "胞外",  "kind": "extracellular", "x_mm": 4,  "y_mm": 2,  "w_mm": 38, "h_mm": 42, "members": ["tnf", "tnfr"], "source": "材料 Fig.1"},
    {"id": "mem", "label": "细胞膜", "kind": "membrane",      "x_mm": 40, "y_mm": 2,  "w_mm": 8,  "h_mm": 94, "source": "材料 Fig.1"},
    {"id": "cyt", "label": "胞质",  "kind": "compartment",   "x_mm": 46, "y_mm": 2,  "w_mm": 80, "h_mm": 52, "members": ["ikk"], "source": "材料 Fig.1"},
    {"id": "nuc", "label": "细胞核", "kind": "nucleus",       "x_mm": 46, "y_mm": 54, "w_mm": 80, "h_mm": 42, "members": ["il6"], "source": "材料 Fig.1"}
  ],
  "legend": {"x_mm": 6, "y_mm": 6, "w_mm": 40, "items": [
    {"label": "激活", "type": "activation"},
    {"label": "抑制", "type": "inhibition"},
    {"label": "磷酸化", "type": "phosphorylation"},
    {"label": "结合", "type": "binding"}
  ]}
}
```

## 字段规则

- **entity**：`id`、`label`、`kind`、`source` 必填；`x_mm/y_mm` 可选（缺省自动布局），
  `w_mm/h_mm` 默认 30×12；`shape` ∈ rounded_rect/circle/ellipse；
  `fill`/`stroke` 可编码数据（值→颜色需在 legend 说明）；`italic` 用于基因/RNA。
  `kind` 见 `naming-rules.md`（含 `transcription_factor`/`kinase`/`enzyme`）。
- **edge**：`from`/`to`/`type`/`source` 必填；`type` 见 `interaction-grammar.md`；
  `label` 可写证据/注释；`confidence` ∈ certain/uncertain（uncertain 渲染为灰色虚线）。
  反馈边（闭合回路）由脚本自动检出并画成弯曲弧线，无需手标。
- **group**：`kind` ∈ extracellular/membrane/cytoplasm/nucleus/organelle/compartment；
  `members` 列出内部实体 id。**受体画在膜上、转录因子画在核内**，不要混放（脚本会
  按 `kind` 校验区室归属）。
- **legend**：`items[].type` 与图内用到的 `edge.type` 一一对应（脚本校验）。

## 输出（脚本自动生成）

- `figureNN.svg` 分层可编辑源（`<text>` 可选、`data-source`/`data-kind`）；
- `figureNN.png` 300 dpi；`figureNN.pdf` 矢量、文字可选；
- `figureNN.spec.json`、`figureNN.data-map.json`（glyph + `source_index` 反向索引）、
  `figureNN.manifest.json`（渲染器 + 导出检查 + `validation_warnings`）。
