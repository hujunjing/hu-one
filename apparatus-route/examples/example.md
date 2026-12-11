# Minimal call example (illustrative)

> 输入/输出为**示意示例**，不是平台正式案例结果；正式案例由平台运行。

## 输入（示意）

`/input/case.json`：

```json
{
  "case_id": "demo-1",
  "task": "依据材料B画出装置流程：原料罐A→计量泵(10 mL/min)→反应釜(120°C)，冷凝回流，废料排出；并给出四个操作步骤的流程图",
  "material": {"pdf": "/input/材料B.pdf"},
  "constraints": {"width_mm": 174, "height_mm": 90, "panel_label": "A"},
  "output_contract": {"figure": "files", "data_map": "files", "uncertainty": "list"}
}
```

## 抽取成 spec（示意，见 `route-spec-schema.md`）

原料罐A(vessel, cylinder, 容量2L) ─物料流→ 计量泵(pump, 10mL/min) ─物料流→
反应釜(reactor, cylinder, 120°C)；冷凝器 ─回流→ 反应釜；反应釜 ─废料→ 废料罐。
步骤用 `step_number` 1..4，边用 `sequence`。

## 调用

```bash
python3 /skills/weekly-skill/scripts/make_route.py spec.json \
  --out-dir /app/output --name figure03
```

## 示意输出

`/app/output/`：`figure03.svg`（分层可编辑源，罐体 `cylinder`、回流弯曲箭头、废料
虚线、参数小字、步骤徽章 1..4）、`figure03.png`（300 dpi）、`figure03.pdf`（矢量、
文字可选）、`figure03.spec.json`、`figure03.data-map.json`（glyph+`source_index`）、
`figure03.manifest.json`。

`result.json` 片段：

```json
{
  "case_id": "demo-1",
  "status": "success",
  "result": {"figure": {"svg": "figure03.svg", "png": "figure03.png", "pdf": "figure03.pdf"},
             "data_map": "figure03.data-map.json"},
  "sources": [{"path": "figure03.data-map.json", "note": "每个部件/边→源 §/页码"}],
  "uncertainty": [{"item": "冷凝器回流流量", "level": "not_reported",
                   "reason": "材料B 未给回流流量"}],
  "change_record": [{"step": "verify", "detail": "泵流量 10 mL/min 与 §1 一致", "source": "材料B §1"}]
}
```