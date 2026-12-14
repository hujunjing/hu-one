# Drawing spec schema (the traceable source of truth)

The spec is a JSON document that the agent writes from the source material and
the helper renders. Every element carries a `source` citation so the figure can
be independently verified. Field names in `output_contract` from
`/input/case.json` take precedence for `result.json`; this file defines the
spec + shared envelope.

```json
{
  "case_id": "from /input/case.json (mandatory)",
  "page": {
    "width_mm": 174, "height_mm": 90, "dpi": 300,
    "font_family": "Noto Sans CJK SC, DejaVu Sans, Arial, sans-serif",
    "base_font_pt": 8
  },
  "entities": [
    {"id": "tnf", "label": "TNF-α", "role": "cytokine",
     "shape": "rounded_rect", "fill": "#dbeafe", "stroke": "#1e3a8a",
     "x_mm": 8, "y_mm": 32, "w_mm": 24, "h_mm": 11,
     "source": "材料A §2.1", "confidence": "certain"}
  ],
  "groups": [
    {"id": "cell", "label": "巨噬细胞", "kind": "containment",
     "x_mm": 40, "y_mm": 22, "w_mm": 44, "h_mm": 26,
     "members": ["tnf", "nfkb"], "source": "材料A Fig.3A"}
  ],
  "edges": [
    {"id": "e1", "from": "tnf", "to": "nfkb", "type": "activation",
     "directed": true, "label": "激活", "source": "材料A §2.2",
     "confidence": "certain"}
  ],
  "legend": {
    "x_mm": 8, "y_mm": 6, "w_mm": 34,
    "items": [{"label": "激活 / 促进", "type": "activation"},
              {"label": "抑制", "type": "inhibition"}]
  },
  "data": [
    {"series": "Precision", "categories": ["A", "B"], "values": [0.71, 0.94],
     "unit": "", "source": "材料B 表1"}
  ],
  "notes": "extraction notes / conflicts",
  "sources": ["global source list (optional)"]
}
```

`page.panel_label`（可选）是子图编号，如 `"A"`/`"B"`，渲染在左上角。

## 数据图表（bar chart）

当 spec 里有 `chart` 时，helper 渲染**分组柱状图**（不画关系示意图）：

```json
{
  "page": {"width_mm": 90, "height_mm": 70, "panel_label": "B"},
  "chart": {
    "kind": "bar",
    "x_label": "Metric", "y_label": "Score (%)",
    "source": "材料B 表1",
    "categories": ["Precision", "Recall", "F1"],
    "series": [
      {"label": "Baseline", "color": "#888888",
       "values": [0.71, 0.66, 0.68], "source": "材料B 表1 第1行"},
      {"label": "Proposed", "color": "#0a8a3a",
       "values": [0.94, 0.91, 0.92], "source": "材料B 表1 第2行"}
    ]
  }
}
```

规则：每个 `series` 带 `source`；`y_label` 写单位（如 `Score (%)`）；图例项与
series 一一对应、颜色一致；数值按给定值绘制（**不做统计计算**），改 `values`
重跑即重绘。series 可选 `errors`（误差线，需 `error_kind`：SD/SEM/CI）与 `n`
（样本量，会写进图例 `(n=…)`）。

## 输出与校验（脚本自动生成）

- `figureNN.svg`（可编辑源）+ `figureNN.png`（300dpi）+ `figureNN.pdf`（矢量）；
- `figureNN.spec.json`（可重绘）；
- `figureNN.data-map.json`：`glyphs`（每个 entity/edge/group 带 `source` 与
  `encoding`）+ `source_index`（源→图元 id 反向索引，双向可核验）；
- `figureNN.manifest.json`：渲染器 + 导出检查 + `validation_warnings`
  （重复 id、悬空边、缺 source/label、布局重叠/出界等）。

## Field rules

1. **`source` is mandatory** on every entity, edge, group, and data series —
   a page/§/quote/field or the explicit marker `not_reported`. Never leave it
   blank; this is the traceability contract.
2. **`confidence`** ∈ `certain` | `uncertain`. A value the material does not
   contain is `null` with `confidence: uncertain` (or listed as
   `not_reported`), never a guessed number.
3. **Coordinates** `x_mm/y_mm` are optional; when omitted the helper auto-lays
   out (layered left→right along directed edges). Sizes default to
   30×12 mm if omitted.
4. **`edge.type`** must be one of the relationship grammar in
   `references/relationship-grammar.md`. Unknown types fall back to an
   undirected line with a warning.
5. **Containment/part-of** goes in `groups` (nesting), not `edges`. A flat
   arrow is the wrong grammar for "包含 / 由…组成 / part of".
6. **Legend items** must map one-to-one to data categories; colors come from a
   fixed palette (activation green, inhibition red, undirected gray) and are
   overridable per edge/entity only when justified.

## result.json envelope (when no output_contract)

```json
{
  "case_id": "...",
  "status": "success | partial | failed | blocked",
  "status_reason": "one line unless success",
  "result": {
    "figure": {"svg": "figure03.svg", "png": "figure03.png",
               "pdf": "figure03.pdf", "spec": "figure03.spec.json"},
    "answers": [{"question": "...", "answer": "...", "confidence": "certain",
                 "source": {"page": 3, "quote": "..."}}]
  },
  "sources": [{"id": "...", "page": 3, "quote": "verbatim"}],
  "uncertainty": [{"item": "...", "level": "uncertain | not_reported",
                   "reason": "..."}],
  "change_record": [{"step": "layout", "detail": "...", "source": "..."}]
}
```

- `status: success` requires all contract fields filled with `certain` evidence
  and all three files present; otherwise `partial`/`failed`/`blocked` with a
  reason.
- `sources` lists the evidence backing the figure; every answer points to it.
- `change_record` records every extraction/layout/edit fix so a reviewer can
  trace the reconstruction.
