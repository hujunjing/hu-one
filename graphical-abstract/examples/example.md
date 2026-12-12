# 调用示例（示意）

> 输入/输出为**示意示例**，不是平台正式案例结果；正式案例由平台运行。
> 字段规范见 `references/abstract-spec-schema.md`。

## 输入（示意）

`/input/case.json`：

```json
{
  "case_id": "demo-1",
  "task": "依据材料C画出图形摘要：缺氧肿瘤→载药纳米粒→渗透加深→抑瘤的
            问题-方法-结果-结论单页图",
  "material": {"pdf": "/input/材料C.pdf"},
  "constraints": {"width_mm": 174, "height_mm": 112, "panel_label": "A"},
  "output_contract": {"figure": "files", "data_map": "files", "uncertainty": "list"}
}
```

## 抽取成 spec（示意，见 `abstract-spec-schema.md`）

- 四面板：`kind: question/method/result/conclusion` + `order` 1..4，每面板
  `points` 写要点、`members` 列内部实体，核心结果面板 `focus: true` 高亮；
  `page.reading_flow: true` 画面板间流程箭头；长句进顶层 `caption` 图注。
- 实体按层级：肿瘤=`tissue`、缺氧区=`sample`(parent=肿瘤)、纳米粒=`device`(双
  边框)、药物=`molecule`(圆, parent=纳米粒)、结论=`cell`(椭圆)。
- 数据编码：`肿瘤 {value:0.8, color_scale:{...}}` 编码填充色；`encoding.palette:
  "colorblind_safe"`；`legend.colorbar` 记录 `min/max/unit/low/high`。
- 边：`leads_to`/`flow`/`causal`/`inhibits`。

## 调用

```bash
python3 /skills/weekly-skill/scripts/make_abstract.py spec.json \
  --out-dir /app/output --name figure03
```

## 示意输出

`/app/output/`：`figure03.svg`（分层源：四面板 + 实体形状 + 箭头 + 图例色阶）、
`figure03.png`（300 dpi）、`figure03.pdf`（矢量、文字可选）、`figure03.spec.json`、
`figure03.data-map.json`（glyph+`source_index`+值编码+`value_source`）、
`figure03.manifest.json`。

`result.json` 片段：

```json
{
  "case_id": "demo-1",
  "status": "success",
  "result": {"figure": {"svg": "figure03.svg", "png": "figure03.png", "pdf": "figure03.pdf"},
             "data_map": "figure03.data-map.json"},
  "sources": [{"path": "figure03.data-map.json", "note": "每个实体/边/面板→源 §/页码"}],
  "uncertainty": [{"item": "渗透深度 +40% 的对照条件", "level": "uncertain",
                   "reason": "材料C 未说明对照组"}],
  "change_record": [{"step": "verify", "detail": "抑瘤率 78% 与 §3 一致", "source": "材料C §3"}]
}
```
