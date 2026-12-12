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

- **entity**：`id`、`label`、`kind`、`source` 必填；`x_mm/y_mm` 可选（缺省或为
  `null` 时自动布局），`w_mm/h_mm` 默认 30×12；`shape` ∈ rounded_rect/circle/ellipse；
  `fill`/`stroke` 可编码数据；`italic` 用于基因/RNA；**`aliases: [...]`** 存同义名/
  旧名（渲染「aka: …」小字 + 进 `data-map`）。`kind` 见 `naming-rules.md`
  （含 `transcription_factor`/`kinase`/`enzyme`）。`complex` 渲染为**双边框**、
  `family` 渲染为**虚线框**（分组形状区分）。
- **数据编码（value → 视觉）**：实体 `value` + `color_scale {min,max,low,high}`
  编码填充色（表达量/显著性/置信度热图）；实体 `value` + `size_scale
  {min,max,min_scale,max_scale}` 编码节点大小（比例作用于 `w_mm/h_mm`，在自动布局
  前生效）；边 `value` + `width_scale {min,max,min_w,max_w}` 编码线宽（作用强度/
  证据强度）。数值来源用 `value_source` 单独记录（缺省取实体/边的 `source`），
  `data-map.json` 同时输出 `value` 与 `value_source`。`value` 无对应 scale 会告警；
  图例会**自动追加**「数据编码」比例尺（渐变条 + 「大小/线宽 ∝ value」），保证
  图例与实际配色/线宽一致。
- **edge**：`from`/`to`/`type`/`source` 必填；`type` 见 `interaction-grammar.md`；
  `label` 可写证据/注释；`confidence` ∈ certain/uncertain（uncertain 渲染为灰色虚线）。
  反馈边（闭合回路）由脚本自动检出并画成弯曲弧线，无需手标。
- **group**：`kind` ∈ extracellular/membrane/cytoplasm/nucleus/organelle/compartment；
  `members` 列出内部实体 id。**受体画在膜上、配体画在胞外、基因/RNA 画在核内**；
  转录因子在**胞质（失活态）或核内（活化态）**均可，脚本只在它落入胞外/膜/细胞器时
  告警。
- **legend**：`items[].type` 与图内用到的 `edge.type` 一一对应（脚本校验）；若某条边
  自定义了 `color`/`dash`，图例对应项必须一致（脚本校验，不一致告警）；`confidence:
  uncertain` 会由图例自动补「不确定（灰虚线）」行；`complex_formation` 在图例里也画
  双线。

## 输出（脚本自动生成）

- `figureNN.svg` 分层可编辑源（`<text>` 可选、`data-source`/`data-kind`）；
- `figureNN.png` 300 dpi；`figureNN.pdf` 矢量、文字可选；
- `figureNN.spec.json`、`figureNN.data-map.json`（glyph + `source_index` 反向索引）、
  `figureNN.manifest.json`（渲染器 + 导出检查 + `validation_warnings`）。
