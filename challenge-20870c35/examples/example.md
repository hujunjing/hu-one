# 调用示例（占位示意）

> **占位示例，禁止复制**：「示例论文」「作者·期刊」「§1」「X%」等全部是占位内容，只
> 演示接口与流程。正式解题时所有内容必须来自实际论文材料，逐项替换，禁止照抄。字段
> 规范见 `references/deck-spec-schema.md`。

## 输入（示意）

`/input/case.json`：

```json
{
  "case_id": "demo-1",
  "task": "把论文组织成 15 分钟、≤12 页的答辩汇报，含讲稿备注与问答准备",
  "material": {"pdf": "/input/论文.pdf"},
  "constraints": {"audience": {"type": "答辩委员会", "prior": "领域内、非本子方向",
                                "concerns": ["创新性", "边界"]},
                  "time_min": 15, "max_slides": 12,
                  "template": {"size": "16:9", "footer": "单位·年份"}},
  "output_contract": {"deck": "files", "evidence_map": "files", "uncertainty": "list"}
}
```

> `output_contract` 字段随案例不同，以实际 `case.json` 为准，逐字段原样写进
> `result.json`。

## 规划（示意）

- 目标「让评委认可方法新颖性」→ 结论只说证据能支撑的强度，方法区别于前人的点必讲；
- 听众「答辩委员会、领域内非本子方向」→ 背景 ≤1 页、术语适度解释、创新点与边界必讲；
- 时长 15 分钟 → 完整五段 + 1 个备用页；每个结果单独 1 页，一页一主张 + `evidence`。

## 抽取成 deck spec（示意）

五段主线：封面 → 问题 → 方法 → 结果（一页一证据）→ 结论与局限 + 备用页；
`goal`/`audience`/`time_min` 写进 spec，每页 `evidence` 标注证据强度，`qna` 预判追问。

## 调用

```bash
python3 /skills/weekly-skill/scripts/make_deck.py deck.json \
  --out-dir /app/output --name deck
```

## 示意输出

`/app/output/`：`deck.pptx`（文本框+备注+页脚+页码+证据标签+备用页标记）、
`deck.pdf`、`preview-1.png`、`deck.spec.json`、`deck.evidence-map.json`
（页→主张/要点/图表→来源 + `goal`/`audience`/`qna` + `source_index`）、
`deck.change-log.json`、`deck.manifest.json`。

`result.json` 片段：

```json
{
  "case_id": "demo-1",
  "status": "success",
  "deck": "files",
  "evidence_map": "files",
  "uncertainty": [],
  "result": {"deck": {"pptx": "deck.pptx", "pdf": "deck.pdf", "png": "preview-1.png"},
             "evidence_map": "deck.evidence-map.json"},
  "sources": [{"path": "deck.evidence-map.json", "note": "每页→论文图/表/章节/页码 + qna"}],
  "uncertainty": [],
  "change_record": [{"target": "结论页措辞", "before": "证明", "after": "提示",
                     "source": "论文 §5", "reason": "证据强度为弱，改措辞不改证据"}]
}
```

编辑已有 deck 用 `read_deck.py`（读起始 deck）+ `edit_deck.py`（原位编辑，保母版），
见 `SKILL.md` 步骤 7。
