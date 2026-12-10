# Validation checklist（画前核对 + 脚本自检）

脚本会把能程序化判断的项写进 `figureNN.manifest.json` 的
`validation_warnings`；下面「人工核对」项由 Agent 看源数据与 PNG 完成。

## A. 数值与图元映射（画前核对）

- [ ] 每个柱高 / 点 y / 热图单元值 / 箱线统计 = 源数据单元格。
- [ ] 误差线长度 = 源数据的 `errors` 列；`error_kind`（SD/SEM/CI）与源一致。
- [ ] 显著性标记（p 值/星号）与源一致，且括号对的组别正确。
- [ ] 无源数据之外的数值、基因/蛋白/物种/化合物名。

## B. 标注校验（脚本自检 + 人工核对）

- [ ] `x_label`/`y_label` 存在且含单位（heatmap 用 `color_label`）。
- [ ] 单位量级正确（μM/mM、ng/mL、a.u. 等；无 1000× 滑移）。
- [ ] 图例项与系列一一对应、颜色一致；系列数 = 图例数。
- [ ] 有误差线必有 `error_kind` 与 `n`；有 `significance` 必有 `p`/`stars` 与 `source`。
- [ ] 数值跨 >3 个量级时考虑 log 轴并说明（脚本会提示）。

## B2. 数据异常（脚本自动写入 `validation_warnings`）

- [ ] 无空值/NaN（脚本计数报出）。
- [ ] `errors` 长度 == `values` 长度（脚本报错并跳过误差线）。
- [ ] 无「误差线 > 数值」的量级异常（脚本逐点检查）。
- [ ] bar 图无非负值外异常（负值提示换编码）。
- [ ] 无过长分类标签（>12 字符提示旋转/缩写）。
- [ ] 箱线图原始 `values` 的分位数写回 `data-map.json`（1.5-IQR 描述性统计）。

## C. 源数据关联

- [ ] 每个 `series` 有 `source`（文件+表+字段+行/单元）。
- [ ] `figureNN.data-map.json` 中每个 glyph 有 `source`，能从图回溯数据、
      从数据定位图元。
- [ ] 编辑型任务：未变图元保留原 `source`，改动逐条进 `change_record`。

## D. 可编辑源与导出

- [ ] SVG 文字是 `<text>`（可编辑），PNG ≥300 dpi，PDF 文字可选、字体嵌入。
- [ ] 尺寸 = `page.width_mm × height_mm`；面板编号（A/B/C）对齐。
- [ ] `pdftotext figureNN.pdf -` 能抽出轴标签、单位、图例、中文/希腊字母。

## E. 诚实与失败处理

- [ ] 缺失列/空值/量级异常/标签过长/字体缺失/导出失败分别说明。
- [ ] `uncertain` 与 `not_reported` 分开标注；`status` 为 `partial`/`failed` 时写
      清 `status_reason`。

## 复现

```bash
python3 scripts/make_chart.py spec.json --out-dir out --name figure01
python3 - <<'PY'
import json
m = json.load(open('out/figure01.manifest.json'))
print(m['renderers']); print(m['checks']); print(m['validation_warnings'])
PY
pdftotext out/figure01.pdf -    # 文字是否可选
```
