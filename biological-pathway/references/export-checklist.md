# Export & self-check checklist（交付前自查）

脚本会把可程序化判断的项写进 `figureNN.manifest.json` 的
`validation_warnings`；「人工核对」项由 Agent 看材料与 PNG 完成。

## A. 实体与命名（画前核对）

- [ ] 基因/RNA 斜体、蛋白正体（对照 `naming-rules.md`）。
- [ ] 物种前缀、同义名/旧名处理正确；无同名异义混用。
- [ ] 复合物/家族/细胞/区室 `kind` 区分，受体在膜上、转录因子在核内。

## B. 相互作用（脚本自检 + 人工核对）

- [ ] `edge.type` 与材料原动词一致（`interaction-grammar.md`）。
- [ ] 磷酸化/泛素化/乙酰化等**带标记**（P/Ub/Ac），与普通激活可区分。
- [ ] 抑制用 T 型短横；结合/复合物无箭头；转运/募集用虚线箭头。
- [ ] 方向未颠倒；反馈环闭合；图例项与用到的 `edge.type` 一一对应。
- [ ] uncertain 边渲染为灰色虚线并在 `data-map.json` 标注（脚本自动）。

## C. 区室与拓扑

- [ ] 胞外/膜/胞质/核/细胞器 `kind` 正确；跨膜受体在膜上。
- [ ] 上下游、分支、反馈环布局清楚；无元素重叠/出界（`layout_check`）。
- [ ] 反馈环由脚本检出并画成弯曲弧线，主流程保持线性（自动布局时）。

（脚本还会按 `kind` 自动校验：`receptor`∈membrane、`ligand`∈extracellular、
`transcription_factor`/`gene`∈nucleus；`gene`/`rna` 显式非斜体会告警。）

## D. 数据编码与图例

- [ ] 颜色/线宽/节点大小↔数据（表达量/显著性/置信度/时间）有 `source`。
- [ ] 图例与配色/线型/标记逐项一致。

## E. 可编辑源与导出

- [ ] SVG 文字是 `<text>`（可编辑）、分层、每图元 `data-source`/`data-kind`。
- [ ] PNG ≥300 dpi；PDF 文字可选、字体嵌入；尺寸=page 的 mm。
- [ ] `pdftotext figureNN.pdf -` 能抽出实体名、中文/希腊字母、标记 P/Ub。

## F. 诚实与失败

- [ ] 缺方向/实体歧义/数据矛盾/字体缺失/导出失败分别说明。
- [ ] `uncertain`/`not_reported` 分开标注；`status` 为 partial/failed 时写清原因。

## 复现

```bash
python3 scripts/make_pathway.py spec.json --out-dir out --name figure03
python3 - <<'PY'
import json
m = json.load(open('out/figure03.manifest.json'))
print(m['renderers']); print(m['checks']); print(m['validation_warnings'])
PY
pdftotext out/figure03.pdf -    # 文字是否可选
```
