# Export & self-check checklist（交付前自查）

脚本把可程序化判断的项写进 `figureNN.manifest.json` 的 `validation_warnings`；
「人工核对」由 Agent 看材料与 PNG 完成。

## A. 部件与参数（画前核对）

- [ ] 部件名/数量/接口与材料一致；同类部件 `label` 带编号区分。
- [ ] `params` 的流量/温度/体积/压力只写材料出现的数值，有 `source`。
- [ ] 罐体用 `cylinder`、里程碑用 `diamond`、步骤用 `step_number`。

## B. 连接与流向

- [ ] `edge.type` 与材料原意一致（`connection-grammar.md`）。
- [ ] 物料实线、能量虚线、信息点线；回流/循环用 `reflux`/`recycle`（弯曲回箭头）。
- [ ] 箭头方向未指反；废料/排放指向 sink，无断头箭头；无 self-loop。
- [ ] 图例项与用到的 `edge.type` 一一对应（脚本校验）。

## C. 步骤与阶段

- [ ] 步骤编号 1..N 与正文顺序逐条对照；分支/循环/终止条件保留。
- [ ] 阶段 `kind: stage` + `goal`；里程碑在阶段内；依赖/推进顺序清楚。

## D. 可编辑源与导出

- [ ] SVG 文字是 `<text>`、分层、每图元 `data-source`/`data-kind`。
- [ ] PNG ≥300 dpi；PDF 文字可选、字体嵌入；尺寸=page 的 mm。
- [ ] `pdftotext figureNN.pdf -` 能抽出部件名、中文标签、参数值、步骤编号。

## E. 诚实与失败

- [ ] 部件缺失/方向不明/参数矛盾/字体缺失/导出失败分别说明。
- [ ] `uncertain`/`not_reported` 分开标注；`status` 为 partial/failed 时写清原因。

## 复现

```bash
python3 scripts/make_route.py spec.json --out-dir out --name figure03
python3 - <<'PY'
import json
m = json.load(open('out/figure03.manifest.json'))
print(m['renderers']); print(m['checks']); print(m['validation_warnings'])
PY
pdftotext out/figure03.pdf -    # 文字是否可选
```