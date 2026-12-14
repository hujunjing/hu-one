# Graphical Abstract spec schema

`make_abstract.py` 的输入是一个 JSON spec，是唯一事实来源，`figureNN.spec.json`
是规范化副本。

> **占位示例，禁止复制**：下面的实体名、数值、来源（「实体A」「材料第X页」等）只
> 演示字段结构与语法。正式解题时**全部内容必须来自实际案例材料**，逐项换成真实
> 名称与真实来源定位，禁止照抄本示例的任何具体名称或数值。

## 完整示例（占位）

```json
{
  "case_id": "case-1",
  "page": {"width_mm": 174, "height_mm": 112, "dpi": 300, "panel_label": "A"},
  "title": "示例题目（替换为材料中的真实主题）",
  "subtitle": "问题 → 方法 → 结果 → 结论",
  "encoding": {"palette": "colorblind_safe"},
  "panels": [
    {"id": "q", "kind": "question", "order": 1,
     "points": ["要点一", "要点二"], "members": ["e1", "e2"], "source": "材料第X页"},
    {"id": "m", "kind": "method", "order": 2,
     "points": ["方法要点"], "members": ["e3"], "source": "材料第X页"},
    {"id": "r", "kind": "result", "order": 3, "focus": true,
     "points": ["核心结果要点（含数值）"], "members": ["e4", "e5"], "source": "材料第X页"},
    {"id": "c", "kind": "conclusion", "order": 4,
     "points": ["结论要点"], "members": ["e6"], "source": "材料第X页"}
  ],
  "entities": [
    {"id": "e1", "label": "实体A", "kind": "tissue", "value": 0.8,
     "color_scale": {"min": 0, "max": 1},
     "value_source": "材料第X页 图Y", "source": "材料第X页"},
    {"id": "e3", "label": "实体B", "kind": "device", "source": "材料第X页"},
    {"id": "e4", "label": "实体C", "kind": "molecule", "source": "材料第X页"}
  ],
  "edges": [
    {"from": "e1", "to": "e2", "type": "leads_to", "source": "材料第X页"},
    {"from": "e3", "to": "e4", "type": "flow", "label": "作用", "source": "材料第X页"}
  ],
  "legend": {
    "x_mm": 4, "y_mm": 4, "w_mm": 42,
    "items": [{"label": "因果", "type": "causal"}, {"label": "流向", "type": "flow"}],
    "colorbar": {"label": "评分", "min": 0, "max": 1, "unit": "a.u.",
                 "low": "#f7fbff", "high": "#08519c"}
  }
}
```

## 字段规则

- **page**：`width_mm`/`height_mm`（默认 174×112）、`dpi`（默认 300）、
  `base_font_pt`（默认 8，<7 会告警「字号过小」）、`panel_label`（子图号）、
  `title`/`subtitle`（主标题，脚本自动居中）、`reading_flow`（true 时在相邻
  面板间画阅读流程箭头，缺省 false）。
- **panels**：`id`/`kind`/`label`/`order`/`points`/`members`/`source`；`kind` ∈
  question/method/result/conclusion（四阶段，脚本校验四要素齐全；`label` 缺省取
  中文阶段名）；`order` 1..N 按「问题→方法→结果→结论」阅读顺序（脚本自动从左到右
  排版，也可给 `x_mm`/`y_mm`/`w_mm`/`h_mm` 手动布局）；`points` 是要点（短句，
  长句进图注）；`members` 列内部实体 id；`focus: true` 高亮核心结果面板（红描边+
  暖底）。缺 `order` 或重复/不连续会告警。
- **caption**（顶层，可选）：图注字符串或列表，渲染在图下方小字；只放「必须进图注、
  不该上图」的内容。
- **entity**：`id`/`label`/`kind`/`source` 必填；`kind` ∈ molecule/cell/tissue/
  material/device/sample（形状见 `entity-rules.md`）；`x_mm/y_mm` 可选（缺省按所在
  面板自动排布）；可选 `parent`（所属父实体 id，表达层级，进 data-map）、
  `value` + `color_scale {min,max,low,high}`（编码填充色）、
  `value` + `size_scale {min,max,min_scale,max_scale}`（编码节点大小，布局前生效）、
  `value_source`（数值来源，缺省取 `source`）。
- **edge**：`from`/`to`/`type`/`source` 必填；`type` ∈ leads_to/causal/flow/
  inhibits/undirected/temporal（箭头/T 短横/虚线）；`label` 可写「释放/抑制」等；
  可选 `value` + `width_scale {min,max,min_w,max_w}`（编码线宽）。
- **encoding.palette**：数据调色板，`colorblind_safe`（默认，蓝序）/`grayscale`
  （灰度打印）/`sequential`（红序，会提示色觉不友好）。调色板只作缺省，实体
  `color_scale` 可显式覆盖 low/high。
- **legend**：`items[].type` 与图内用到的 `edge.type` 一一对应（脚本校验）；
  `colorbar` 记录色阶 `label`/`min`/`max`/`unit`/`low`/`high`，脚本在 legend 里
  画渐变条 + 单位刻度。

## 输出（脚本自动生成）

- `figureNN.svg` 分层可编辑源（`<text>` 可选、`data-source`/`data-kind`/
  `data-panel`/`data-focus`）；
- `figureNN.png` 300 dpi；`figureNN.pdf` 矢量、文字可选、字体嵌入（`pdffonts` 检查）；
- `figureNN.spec.json`、`figureNN.data-map.json`（glyph + `source_index` +
  `value`/`value_source`/`parent`/`phase`/编码）、`figureNN.manifest.json`
  （渲染器 + 导出检查 + 字体嵌入 + `validation_warnings` + palette）。
