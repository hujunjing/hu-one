# 调用示例（占位示意）

> **占位示例，禁止复制**：「示例论文」「作者·期刊」「§1」「旧文字」等全部是占位内容，
> 只演示接口与流程。正式解题时所有内容必须来自实际论文/起始 deck，逐项替换，禁止
> 照抄任何具体名称、数值或引用。字段规范见 `references/deck-spec-schema.md` 与
> `references/edit-rules.md`。

## 模式 A：从论文生成（示意）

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

> `output_contract` 字段随案例不同，以实际 `case.json` 为准，逐字段原样写进
> `result.json`。

抽取 deck spec（五段主线：封面 → 问题 → 方法 → 结果 → 结论与局限），然后：

```bash
python3 /skills/weekly-skill/scripts/make_deck.py /app/work/deck.json \
  --out-dir /app/output --name deck
```

输出：`deck.pptx`（可编辑：文本框+备注+页脚+页码）、`deck.pdf`、`preview-1.png`、
`deck.spec.json`、`deck.evidence-map.json`、`deck.change-log.json`、`deck.manifest.json`。

## 模式 B：编辑已有 deck（示意）

起始 deck 已给出，要求「换受众为同行、第 3 页压缩、插入 Fig.2 原图」：

```bash
# 1) 先读起始 deck，拿到每页标题/要点/备注/图与尺寸
python3 /skills/weekly-skill/scripts/read_deck.py /input/start.pptx \
  --out /app/work/start_summary.json
```

再写 edit spec（只改要动的页）：

```json
{
  "version": 2,
  "edits": [
    {"slide": 3, "replace": [{"find": "旧文字", "replace": "新文字"}]},
    {"slide": 5, "insert_figure": {"path": "fig2.png",
                                   "x_in": 7.0, "y_in": 1.5, "w_in": 5.5, "h_in": 4.0}}
  ],
  "change_record": [
    {"target": "第3页要点", "before": "旧文字", "after": "新文字",
     "source": "用户指令", "reason": "换受众：术语改同行可读"}
  ]
}
```

```bash
python3 /skills/weekly-skill/scripts/edit_deck.py /input/start.pptx \
  /app/work/edit.json --out-dir /app/output --name deck
```

输出：`deck.pptx`（原位改，母版/未改页逐字节不变）、`deck.edit-log.json`
（每条 applied / not_found）。再用 LibreOffice 渲染 `deck.pdf` 复核。

## result.json 片段（示意）

```json
{
  "case_id": "demo-1",
  "status": "success",
  "deck": "files",
  "evidence_map": "files",
  "uncertainty": [],
  "result": {"deck": {"pptx": "deck.pptx", "pdf": "deck.pdf", "png": "preview-1.png"},
             "evidence_map": "deck.evidence-map.json",
             "edit_log": "deck.edit-log.json"},
  "sources": [{"path": "deck.evidence-map.json", "note": "每页→论文图/表/章节/页码"}],
  "uncertainty": [],
  "change_record": [{"target": "第3页要点", "before": "旧文字", "after": "新文字",
                     "source": "用户指令", "reason": "换受众改写"}]
}
```
