# 调用示例（占位示意）

> **占位示例，禁止复制**：下面的「材料C」「实体A/B/C」「+40%」「78%」等全部是占位
> 内容，只演示接口与流程。正式解题时**所有内容必须来自实际案例材料**，逐项替换，
> 禁止照抄本示例的任何具体名称、数值或来源。
> 字段规范见 `references/abstract-spec-schema.md`。

## 输入（示意）

`/input/case.json`：

```json
{
  "case_id": "demo-1",
  "task": "依据材料C画出图形摘要：…（真实材料的问题-方法-结果-结论单页图）",
  "material": {"pdf": "/input/材料C.pdf"},
  "constraints": {"width_mm": 174, "height_mm": 112, "panel_label": "A"},
  "output_contract": {"figure": "files", "data_map": "files", "uncertainty": "list"}
}
```

> `output_contract` 的字段名**随案例不同而不同**，必须以 `/input/case.json` 里的
> 实际字段为准，逐字段原样写进 `result.json`。

## 抽取成 spec（示意，见 `abstract-spec-schema.md`）

- 四面板：`kind: question/method/result/conclusion` + `order` 1..4，每面板
  `points` 写要点、`members` 列内部实体，核心结果面板 `focus: true` 高亮；
  `page.reading_flow: true` 画面板间流程箭头；长句进顶层 `caption` 图注。
- 实体按层级归类 `kind`（tissue/cell/device/molecule/sample/material），用
  `parent` 表达包含关系（如「实体B ∈ 实体A」写 `实体B.parent = 实体A`）。
- 数据编码：至少一个核心结果给 `value` + `color_scale`（或 `size_scale`/边
  `width_scale`）；`encoding.palette: "colorblind_safe"`；`legend.colorbar`
  记录 `min/max/unit/low/high`。
- 边：`leads_to`/`flow`/`causal`/`inhibits`，`from` 上游 `to` 下游。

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
  "figure": "files",
  "data_map": "files",
  "uncertainty": [],
  "result": {"figure": {"svg": "figure03.svg", "png": "figure03.png", "pdf": "figure03.pdf"},
             "data_map": "figure03.data-map.json"},
  "sources": [{"path": "figure03.data-map.json", "note": "每个实体/边/面板→材料页码/段落"}],
  "uncertainty": [{"item": "…的对照条件", "level": "uncertain", "reason": "材料未说明"}],
  "change_record": [{"step": "verify", "detail": "…与材料一致", "source": "材料第X页"}]
}
```

> 上例的 `figure`/`data_map`/`uncertainty` 是 `output_contract` 的示意字段，实际以
> `/input/case.json` 为准；`result`/`sources`/`change_record` 是防御性补充字段。
