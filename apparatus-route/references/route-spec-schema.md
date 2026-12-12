# Route spec schema

`make_route.py` 的输入是一个 JSON spec，是唯一事实来源，`figureNN.spec.json` 是
规范化副本。

## 部件方框 / 罐体 / 泵阀 / 步骤 / 里程碑

```json
{
  "case_id": "case-1",
  "page": {"width_mm": 174, "height_mm": 90, "dpi": 300, "panel_label": "A"},
  "entities": [
    {"id": "tankA", "label": "原料罐 A", "kind": "vessel", "shape": "cylinder",
     "x_mm": 6, "y_mm": 30, "w_mm": 26, "h_mm": 26,
     "params": [{"key": "容量", "value": "2 L", "source": "§1"}], "source": "材料 §1"},
    {"id": "pump", "label": "计量泵", "kind": "pump", "x_mm": 46, "y_mm": 38,
     "w_mm": 30, "h_mm": 12,
     "params": [{"key": "流量", "value": "10 mL/min", "source": "§1"}], "source": "材料 §1"},
    {"id": "s1", "label": "称量样品", "kind": "step", "step_number": 1,
     "x_mm": 8, "y_mm": 16, "w_mm": 34, "h_mm": 14, "source": "方法 §1"},
    {"id": "m1", "label": "装置搭建", "kind": "milestone", "shape": "diamond",
     "x_mm": 10, "y_mm": 34, "w_mm": 28, "h_mm": 14, "source": "研究内容 §1"}
  ],
  "edges": [
    {"from": "tankA", "to": "pump", "type": "material_flow", "source": "§1"},
    {"from": "pump", "to": "reactor", "type": "material_flow", "source": "§1"},
    {"from": "cond", "to": "reactor", "type": "reflux", "source": "§2"},
    {"from": "reactor", "to": "waste", "type": "waste", "source": "§3"}
  ],
  "groups": [
    {"id": "st1", "label": "阶段一：方案设计", "kind": "stage",
     "goal": "目标：确定工艺", "x_mm": 4, "y_mm": 18, "w_mm": 48, "h_mm": 64,
     "members": ["m1"], "source": "研究内容 §1"}
  ],
  "legend": {"x_mm": 4, "y_mm": 4, "w_mm": 40, "items": [
    {"label": "物料流向", "type": "material_flow"},
    {"label": "回流", "type": "reflux"},
    {"label": "废料", "type": "waste"}
  ]}
}
```

## 字段规则

- **entity**：`id`、`label`、`kind`、`source` 必填（`role` 是 `kind` 的兼容别名，
  新 spec 一律写 `kind`）；`x_mm/y_mm` 可选（缺省或为 `null` 时自动布局）；
  `w_mm/h_mm` 默认 30×12。`shape` ∈ rounded_rect/circle/ellipse/**cylinder**/
  **diamond**（罐体用 cylinder，里程碑/判断用 diamond）。`params` 为 `[{key, value,
  source}]`，写进节点内小字。`italic: true` 使标签斜体（基因/物种名）。`step_number`
  用于编号步骤（流程图）；**并行支路**用 `step_suffix`（如 `3a`/`3b` 各设
  `step_number:3` + `step_suffix:"a"/"b"`）。`kind: decision` 渲染为菱形（须 ≥2
  出口边），`kind: start/end/termination` 渲染为双边框节点，`kind: fork/join` 渲染
  为并行分流/合流横条（fork 须 ≥2 出口、join 须 ≥2 入口，无 label 不告警）。可选
  `ports: [{id, side, label?}]` 表达部件**接口**，边用 `from_port`/`to_port` 对齐到
  端口。可选 `value` + `color_scale {min,max,low,high}` 把数值编码成填充色。
- **edge**：`from`/`to`/`type`/`source` 必填；`type` 见 `connection-grammar.md`；
  `label` 可写「是/否/迭代优化」等；`confidence` ∈ certain/uncertain（uncertain 渲染
  为灰虚线，表示方向/存在性证据不足）。可选 `from_port`/`to_port` 对齐接口；可选
  `value` + `width_scale {min,max,min_w,max_w}` 把数值（流量/通量）编码成线宽。
- **group**：技术路线阶段用 `kind: "stage"` + `goal` + 可选 `inputs`/`outputs`/
  `methods`/`depends_on`（字符串列表，`depends_on` 指向其他 stage id，渲染「依赖」，
  脚本查未知引用与环）。**装配关系**用 `kind: "assembly"`（或 `unit`）+ `members`
  列内部部件/子装配，`parent` 指向父装配实现「部件→子单元→整机」嵌套（父框先画，
  脚本查 parent 缺失与环）。装置图通常不用 stage，技术路线图不用 assembly。
- **legend**：`items[].type` 与图内用到的 `edge.type` 一一对应（脚本校验）；颜色/线宽
  编码的比例尺说明写入 `data-map.json` 或图例。

## 输出（脚本自动生成）

- `figureNN.svg` 分层可编辑源（`<text>` 可选、`data-source`/`data-kind`）；
- `figureNN.png` 300 dpi；`figureNN.pdf` 矢量、文字可选；
- `figureNN.spec.json`、`figureNN.data-map.json`（glyph + `source_index` + 编码）、
  `figureNN.manifest.json`（渲染器 + 导出检查 + `validation_warnings`）。