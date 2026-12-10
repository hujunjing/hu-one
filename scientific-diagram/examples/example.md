# Minimal call example (illustrative)

> 下面输入/输出是**示意示例**，不是评测平台的正式案例结果。正式案例由平台运行；
> 不要把这个示例当作已打分的答案。

## 输入

`/input/case.json`（示意）：

```json
{
  "case_id": "demo-01",
  "task": "依据材料A画出 TNF-α 经 NF-κB 促进炎症、IL-10 抑制 NF-κB 的关系示意",
  "material": {"pdf": "/input/材料A.pdf"},
  "constraints": {"width_mm": 120, "height_mm": 80, "target": "双栏期刊"},
  "output_contract": {"figure": "files", "entity_source_map": "list",
                      "uncertainty": "list"}
}
```

## 调用（Agent 按 SKILL.md 执行）

```bash
# 1) 读材料 → 抽取实体/关系 → 写 spec
python3 /skills/weekly-skill/scripts/make_diagram.py spec.json \
  --out-dir /app/output --name figure03
```

## 抽取结果（spec 片段，每项带来源）

```json
{
  "entities": [
    {"id": "tnf",  "label": "TNF-α", "source": "材料A §2.1", "confidence": "certain"},
    {"id": "nfkb", "label": "NF-κB", "source": "材料A Fig.3A", "confidence": "certain"},
    {"id": "il10", "label": "IL-10", "source": "材料A §2.3", "confidence": "certain"}
  ],
  "edges": [
    {"from": "tnf", "to": "nfkb", "type": "activation", "source": "材料A §2.2"},
    {"from": "il10", "to": "nfkb", "type": "inhibition", "source": "材料A §2.3"}
  ]
}
```

## 示意输出

`/app/output/` 下产出：`figure03.svg`（分层可编辑源）、`figure03.png`（300 dpi）、
`figure03.pdf`（矢量、文字可选）、`figure03.spec.json`（可重绘/审计）、
`figure03.manifest.json`（渲染器与导出检查记录）。

`result.json` 片段：

```json
{
  "case_id": "demo-01",
  "status": "success",
  "result": {
    "figure": {"svg": "figure03.svg", "png": "figure03.png", "pdf": "figure03.pdf"},
    "entity_source_map": [
      {"entity": "TNF-α", "source": "材料A §2.1"},
      {"entity": "NF-κB", "source": "材料A Fig.3A"},
      {"entity": "IL-10", "source": "材料A §2.3"}
    ]
  },
  "uncertainty": [],
  "change_record": [
    {"step": "verify", "detail": "IL-10→NF-κB 为抑制，已画 T 型短横", "source": "材料A §2.3"}
  ]
}
```

## 说明

- 本示例的 `uncertainty` 为空只因它是示意；真实运行通常非空。
- `entity_source_map` 证明每个实体都能回到原文，是「可核验」的直接体现。
