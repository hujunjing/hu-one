# Export checklist (交付前逐项自查)

Run before writing `result.json`. Each failed item is a fix or an honest
`uncertain`/`partial` note — never silently shipped.

## A. 可编辑源文件（SVG）

- [ ] SVG 格式正确（XML 可解析）。
- [ ] 文字是 `<text>` 元素（可选、可替换字体），不是转曲/位图。
- [ ] 有语义分层 `<g id="layer-groups|layer-edges|layer-entities|layer-legend">`。
- [ ] 每个实体/边/图例项带 `data-source` 属性（可溯源）。
- [ ] `<metadata>` 含 `case_id` 与提取说明。

## B. 导出件

- [ ] **PNG**：分辨率 ≥300 dpi；像素尺寸 ≈ `width_mm/25.4×dpi`；
      颜色模式 RGB 或 RGBA。
- [ ] **PDF**：矢量、字体嵌入、文字可选（`pdftotext file.pdf` 能抽出标签，
      含中文/希腊字母）；页面尺寸 = 目标 mm。
- [ ] 尺寸：`width_mm × height_mm` 与目标一致（单栏 ~89 mm、双栏 ~174/183 mm
      是常见期刊宽度，按 case 的 `constraints` 为准）。

## C. 字体与特殊字符

- [ ] 中文/希腊/上下标字符无豆腐块：`fc-list :lang=zh` 有 CJK 字体；
      `font_family` 链含 CJK（默认 `Noto Sans CJK SC, DejaVu Sans, ...`）。
- [ ] 特殊符号（α β γ → ⊥ ①② 等）在 PNG 渲染中可见、PDF 文字层可检索。

## D. 图面与映射

- [ ] 无元素重叠、无文字溢出盒子、无引导线交叉（看渲染 PNG；
      `manifest.json` 的 `layout_warnings` 应为空）。
- [ ] 抑制用 T 型短横、激活用箭头、包含用容器框（对照
      `relationship-grammar.md`）。
- [ ] 图例项数与数据分类数一致；颜色/标记与数据逐项对应。
- [ ] 每个数值/单位都能回到 `data[].source`；无来源外数值。
- [ ] 子图编号 `panel_label`（A/B/C）与轴单位已渲染。

## E. 可复核与诚实

- [ ] 每个元素有 `source`；`uncertain` 与 `not_reported` 分别标注。
- [ ] 编辑型任务：未变元素保持原 `source`，改动逐条进 `change_record`。
- [ ] 导出失败的格式在 `status`/`status_reason` 说明，并保留 SVG 可编辑源。
- [ ] 交付件含 `.spec.json`（可重绘）与 `.manifest.json`（渲染器/导出检查/
      布局警告）。

## 复现命令

```bash
python3 scripts/make_diagram.py spec.json --out-dir out --name figure03
# 检查
python3 - <<'PY'
import json
m = json.load(open('out/figure03.manifest.json'))
print(m['renderers']); print(m['checks']); print(m['layout_warnings'])
PY
pdftotext out/figure03.pdf -   # PDF 文字是否可选
```
