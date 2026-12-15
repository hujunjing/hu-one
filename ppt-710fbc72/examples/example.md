# 最小调用示例（占位，禁止照抄）

> 本示例只演示接口与调用方式，所有内容均为占位符（`示例论文`、`Fig.X`、`X%`、`§X`）。
> 正式解题时全部替换为案例论文的真实内容与真实来源定位，本示例不冒充正式案例结果。

## 1. 输入：论文/材料 + 模板

- `/input/material/paper.pdf`（实际论文，运行时真实提供）
- `/input/material/figures/`（论文配图，png/jpg）
- `/input/template.pptx`（组织方给的模板：含母版/版式/占位符/主题字体色）
- `/input/case.json`：`case_id` + `output_contract`（按题面逐字段返回）

## 2. 读模板

```bash
python3 scripts/read_template.py /input/template.pptx --out /app/work/template_profile.json
```

得到尺寸、`majorFont/minorFont`（latin+ea）、`accent1..6`、各版式占位符位置。

## 3. 写 deck spec（`/app/work/deck.json`）

```json
{
  "case_id": "case-1", "version": 1,
  "goal": "让评委认可方法新颖性",
  "audience": {"type": "答辩委员会", "prior": "领域内", "concerns": ["创新性"]},
  "time_min": 15, "max_slides": 12,
  "template": {"size": "16:9", "footer": "单位 · 年份"},
  "deck_title": "示例论文标题",
  "slides": [
    {"kind": "title", "title": "示例论文标题", "subtitle": "作者·期刊·年份",
     "notes": "开场一句话", "source": "论文标题页"},
    {"kind": "content", "title": "研究问题", "claim": "一句话主张", "evidence": "强",
     "bullets": [{"text": "现有方法缺陷", "figure_ref": "Fig.1", "source": "§1"}],
     "notes": "只讲结论，细节进备注", "source": "§1"},
    {"kind": "figure", "title": "核心结果", "claim": "数值主张 X%", "evidence": "中",
     "figure": {"ref": "Fig.2", "caption": "图注照抄", "path": "figures/fig2.png",
                 "source": "§3 Fig.2"},
     "notes": "强调这张图的趋势", "source": "§3"}
  ],
  "qna": [{"question": "对照为何选X？", "answer_point": "一句话口径",
            "cite_slide": 2, "source": "§3"}],
  "change_record": []
}
```

## 4. 套模板生成

```bash
python3 scripts/make_deck.py /app/work/deck.json \
  --out-dir /app/output --name deck --template /input/template.pptx
```

产出：`deck.pptx`（继承模板母版/版式/主题）、`deck.pdf`、`preview-1.png`、
`deck.evidence-map.json`、`deck.manifest.json`、`deck.spec.json`。

## 5. 示意输出（标注为示例）

```json
{
  "case_id": "case-1",
  "status": "success",
  "result": {"deck": {"pptx": "deck.pptx", "pdf": "deck.pdf", "png": "preview-1.png"},
             "evidence_map": "deck.evidence-map.json", "manifest": "deck.manifest.json"},
  "sources": [{"path": "deck.evidence-map.json", "note": "每页→论文图/表/章节"}],
  "uncertainty": ["模板未指定 CJK 字体，导出中文可能回退为系统默认"],
  "change_record": []
}
```
