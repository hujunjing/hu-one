# Minimal call example (illustrative)

> 输入/输出为**示意示例**，不是平台正式案例结果；正式案例由平台运行。

## 输入（示意）

`/input/case.json`：

```json
{
  "case_id": "demo-1",
  "task": "依据材料A画出 TNF-α 结合 TNFR1 后募集 IKK、IKK 磷酸化 NF-κB、NF-κB 入核激活 IL6，SOCS3 反馈抑制 IKK 的通路图",
  "material": {"pdf": "/input/材料A.pdf"},
  "constraints": {"width_mm": 174, "height_mm": 100, "panel_label": "A"},
  "output_contract": {"figure": "files", "data_map": "files", "uncertainty": "list"}
}
```

## 抽取成 spec（示意，见 `pathway-spec-schema.md`）

TNF-α(ligand) ─结合→ TNFR1(receptor, 膜) ─募集→ IKK(**complex** 双边框, 胞质)
─磷酸化→ NF-κB(complex, 胞质) ─转位→ NF-κB(核) ─激活→ *IL6*(gene, 核)
─激活→ SOCS3(protein, 胞质) ─抑制⊣ IKK。区室用 `groups`（胞外/膜/胞质/核）。

数值可编码进视觉：`NF-κB {value: 60, color_scale:{...}}` 编码填充色（表达量热图）、
`{value: 60, size_scale:{...}}` 编码节点大小、边 `{value: 5, width_scale:{...}}`
编码线宽（证据强度），每个值给 `value_source`（缺省取 `source`）；`complex` 自动
双边框、`family` 自动虚线框；同义名/旧名写 `aliases: ["TNF", "cachectin"]`，渲染为
节点下「aka: …」小字。

## 调用

```bash
python3 /skills/weekly-skill/scripts/make_pathway.py spec.json \
  --out-dir /app/output --name figure03
```

## 示意输出

`/app/output/`：`figure03.svg`（分层可编辑源，实体带 `data-kind`、边带
`data-type`，磷酸化画 P 标记、基因 *IL6* 斜体、complex 双边框、family 虚线框、
数值编码填充色/节点大小/线宽）、`figure03.png`（300 dpi）、`figure03.pdf`
（矢量、文字可选）、`figure03.spec.json`、`figure03.data-map.json`
（glyph+`source_index`+值编码）、`figure03.manifest.json`。

`result.json` 片段：

```json
{
  "case_id": "demo-1",
  "status": "success",
  "result": {"figure": {"svg": "figure03.svg", "png": "figure03.png", "pdf": "figure03.pdf"},
             "data_map": "figure03.data-map.json"},
  "sources": [{"path": "figure03.data-map.json", "note": "每个实体/边→源 §/页码"}],
  "uncertainty": [{"item": "SOCS3→IKK 的抑制方向", "level": "uncertain",
                   "reason": "材料A 仅称'反馈抑制'，未标方向"}],
  "change_record": [{"step": "verify", "detail": "IL6 为基因名，已斜体", "source": "材料A §3"}]
}
```
