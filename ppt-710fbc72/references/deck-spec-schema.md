# Deck spec schema（模板套用与格式适配）

`make_deck.py` 的输入是 JSON deck spec，是唯一事实来源；`deck.spec.json` 是规范化
副本。编辑任务用 `edit_spec`（见 `edit-rules.md`），由 `edit_deck.py` 原位应用。

> **占位示例，禁止复制**：「示例论文」「作者·期刊」「§1」「X%」等只演示字段结构与
> 语法。正式解题时全部换成实际论文的真实内容与真实来源定位，禁止照抄。

## 完整示例（占位）

```json
{
  "case_id": "case-1",
  "version": 1,
  "goal": "让评委认可方法新颖性",
  "audience": {"type": "答辩委员会", "prior": "领域内、非本子方向",
               "concerns": ["创新性", "边界"]},
  "time_min": 15, "max_slides": 12,
  "template": {"size": "16:9", "font": "Arial", "footer": "单位/会议 · 年份"},
  "deck_title": "示例论文标题（替换为真实标题）",
  "slides": [
    {"kind": "title", "title": "示例论文标题", "subtitle": "作者·期刊·年份",
     "notes": "开场一句话：问题 + 贡献", "source": "论文标题页"},
    {"kind": "section", "title": "研究问题", "notes": "过渡语", "source": "论文 §1"},
    {"kind": "content", "title": "研究背景与问题",
     "claim": "一句话主张", "evidence": "强",
     "bullets": [{"text": "现有方法缺陷", "level": 0, "figure_ref": "Fig.1",
                   "source": "论文 §1 第2段"}],
     "notes": "因听众 X 只讲结论，细节见 §1", "source": "论文 §1"},
    {"kind": "figure", "title": "核心结果", "claim": "数值主张", "evidence": "中",
     "figure": {"ref": "Fig.2", "caption": "图注照抄", "path": "figures/fig2.png",
                 "source": "论文 §3 Fig.2"},
     "notes": "讲这张图强调什么", "source": "论文 §3"},
    {"kind": "conclusion", "title": "结论与局限",
     "claim": "结论一句话", "evidence": "强",
     "bullets": [{"text": "结论…", "source": "论文 §5"},
                 {"text": "局限…", "source": "论文 §5"}],
     "notes": "主动说边界", "source": "论文 §5"},
    {"kind": "backup", "title": "对照设计细节", "claim": "对照选 X 的理由",
     "evidence": "强", "bullets": [{"text": "理由…", "source": "论文 §3"}],
     "notes": "被追问时翻到这页", "source": "论文 §3"}
  ],
  "qna": [
    {"question": "对照为何选 X？", "answer_point": "一句话口径",
     "cite_slide": 5, "source": "论文 §3 对照设计"}
  ],
  "change_record": []
}
```

## 字段规则

- **goal / audience / time_min / max_slides**：报告目标、听众 `{type, prior, concerns[]}`、
  时长、页数上限；任一缺失脚本告警。
- **version / change_record**：迭代轮次与逐条修改记录（见 `edit-rules.md`）。
- **template**：`size` ∈ 16:9（默认）/4:3/16:10；`footer` 页脚。
  题面给了模板 `.pptx` 时**用 `--template` 传入**，母版/版式/主题/字体/颜色取自模板，
  不手填 `font` 覆盖（见 `template-rules.md`）。无模板时才用内置 16:9 母版。
- **套用命令**：`make_deck.py deck.spec.json --out-dir out --name deck [--template 模板.pptx]`。
- **slides[]**：每页一个 `kind`，字段见下表。

| kind | 用途 | 关键字段 |
|-|-|-|
| `title` | 封面 | `title`、`subtitle`、`notes`、`source` |
| `section` | 章节过渡 | `title`、`notes`、`source` |
| `content` | 一页一主张 | `title`、`claim`、`evidence`、`bullets[]`、`notes`、`source` |
| `figure` | 图/表结果页 | `title`、`claim`、`evidence`、`figure{ref,caption,path,source}`、`notes`、`source` |
| `conclusion` | 结论与局限 | `title`、`claim`、`evidence`、`bullets[]`、`notes`、`source` |
| `backup` | 备用页（Q&A 用） | 同 `content`，标题自动加「备用 ·」 |

- **evidence**：`强 / 中 / 弱`，脚本在标题旁渲染 `[证据：强]` 标签。
- **bullets[]**：`text`、`level`、`figure_ref`（照抄 `Fig.2`/`Table 1`/`Eq.3`）、`source`。
- **figure**：`ref`/`caption`（照抄）/`path`（png/jpg/jpeg/gif/bmp，缺失或坏格式告警）/`source`。
- **qna[]**：`question`、`answer_point`、`cite_slide`、`source`（可选，备用 Q&A）。
- **notes**：讲解备注，**不得重复页面文字**（`evidence-rules.md`）。

## 输出（脚本自动生成）

- `deck.pptx` 可编辑演示（文本框 + 演讲者备注 + 页脚 + 页码 + 证据标签 + 备用页标记）；
- `deck.pdf`（LibreOffice 预览）、`preview-1.png`；
- `deck.spec.json`、`deck.evidence-map.json`（页→主张/要点/图表→来源 + `goal`/
  `audience`/`qna` + 反向 `source_index`）、`deck.change-log.json`、`deck.manifest.json`。
