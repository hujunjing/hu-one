# 调用示例（占位示意）

> **占位示例，禁止复制**：「示例论文」「作者·期刊」「§1」「+5.2%」等全部是占位内容，
> 只演示接口与流程。正式解题时所有内容必须来自实际论文材料，逐项替换，禁止照抄。
> 字段规范见 `references/deck-spec-schema.md`。

## 输入（示意）

`/input/case.json`：

```json
{
  "case_id": "demo-1",
  "task": "把论文转成 15 分钟、≤12 页的学术汇报，含讲稿备注",
  "material": {"pdf": "/input/论文.pdf"},
  "constraints": {"template": {"size": "16:9", "footer": "单位·年份"},
                  "max_slides": 12, "audience": "领域同行"},
  "output_contract": {"deck": "files", "evidence_map": "files", "uncertainty": "list"}
}
```

> `output_contract` 字段随案例不同，以 `/input/case.json` 实际字段为准，逐字段原样
> 写进 `result.json`。

## 抽取成 deck spec（示意）

- 主线五段：封面 → 问题 → 方法 → 结果（2–3 页，一页一证据）→ 结论与局限。
- 每页 `kind`：title/section/content/figure/conclusion；`claim` 一句话主张，
  `bullets` 短短语，`figure_ref` 照抄论文编号，`notes` 不重复页面文字。
- `template.footer` 写页脚，主题色不改。

## 调用

```bash
python3 /skills/weekly-skill/scripts/make_deck.py deck.json \
  --out-dir /app/output --name deck
```

## 示意输出

`/app/output/`：`deck.pptx`（可编辑：文本框 + 备注 + 页脚 + 页码）、`deck.pdf`
（预览）、`preview-1.png`、`deck.spec.json`、`deck.evidence-map.json`
（页→主张/要点/图表→来源 + `source_index`）、`deck.manifest.json`。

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
  "sources": [{"path": "deck.evidence-map.json", "note": "每页→论文图/表/章节/页码"}],
  "uncertainty": [{"item": "某数值的对照条件", "level": "uncertain", "reason": "论文未说明"}],
  "change_record": [{"target": "Fig.2 编号", "before": "草稿写 Fig.3",
                     "after": "Fig.2", "source": "论文 §3", "reason": "与正文引用一致"}]
}
```
