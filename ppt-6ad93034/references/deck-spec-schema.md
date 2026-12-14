# Deck spec schema（学术 PPT 生成与编辑）

`make_deck.py` 的输入是 JSON deck spec，是唯一事实来源；`deck.spec.json` 是
规范化副本。编辑任务用 `edit_spec`（见 `edit-rules.md`），由 `edit_deck.py`
原位应用。

> **占位示例，禁止复制**：下面的标题、主张、数值、来源（「示例论文」「作者·期刊」
> 「§1」等）只演示字段结构与语法。正式解题时全部换成实际论文的真实内容与真实来源
> 定位，禁止照抄任何具体名称、数值或引用。

## 完整示例（占位）

```json
{
  "case_id": "case-1",
  "version": 1,
  "template": {"size": "16:9", "font": "Arial", "footer": "单位/会议 · 年份"},
  "deck_title": "示例论文标题（替换为真实标题）",
  "audience": "领域同行", "time_min": 15, "max_slides": 12,
  "slides": [
    {"kind": "title", "title": "示例论文标题", "subtitle": "作者·期刊·年份",
     "notes": "开场一句话：问题 + 本文贡献。", "source": "论文标题页"},
    {"kind": "section", "title": "研究问题", "notes": "过渡语", "source": "论文 §1"},
    {"kind": "content", "title": "研究背景与问题",
     "claim": "一句话主张（本文解决 X 问题）",
     "bullets": [
       {"text": "现有方法缺陷", "level": 0, "figure_ref": "Fig.1", "source": "论文 §1 第2段"},
       {"text": "本文思路", "level": 0, "source": "论文 §1 第4段"}
     ],
     "notes": "强调缺陷是动机；不展开细节。", "source": "论文 §1"},
    {"kind": "figure", "title": "核心结果",
     "claim": "数值主张（如：精度提升 X%，单位照抄）",
     "figure": {"ref": "Fig.2", "caption": "图注照抄", "path": "figures/fig2.png",
                "source": "论文 §3 Fig.2"},
     "notes": "讲这张图强调什么。", "source": "论文 §3"},
    {"kind": "conclusion", "title": "结论与局限",
     "bullets": [{"text": "结论…", "source": "论文 §5"},
                 {"text": "局限…", "source": "论文 §5"}],
     "notes": "收尾 + 主动说局限。", "source": "论文 §5"}
  ],
  "change_record": []
}
```

## 字段规则

- **template**：`size` ∈ 16:9（默认）/4:3/16:10；`font` 默认 Arial（CJK 由渲染器
  回退）；`footer` 页脚文字（内容页左下角）；主题色固定（主色深蓝 `1F4E79`、强调
  红 `C00000`），不改题给模板的配色/页脚规则。
- **version / change_record**：`version` 为整数轮次（1、2、3…）；`change_record`
  为 `[{target, before, after, source, reason}]`，记录每轮改了哪页、改前改后、
  依据与理由，未改页面保留原 `source`（迭代规则见 `edit-rules.md`）。
- **deck_title / audience / time_min / max_slides**：题目给的元信息，`max_slides`
  超限会告警。
- **slides[]**：每页一个 `kind`，字段见下表。

| kind | 用途 | 关键字段 |
|-|-|-|
| `title` | 封面 | `title`、`subtitle`、`notes`、`source` |
| `section` | 章节过渡 | `title`、`notes`、`source` |
| `content` | 一页一主张 | `title`、`claim`、`bullets[]`、`notes`、`source` |
| `figure` | 图/表结果页 | `title`、`claim`、`figure{ref,caption,path,source}`、`notes`、`source` |
| `conclusion` | 结论与局限 | `title`、`bullets[]`、`notes`、`source` |

- **bullets[]**：`text`（短短语）、`level`（0 主/1 次）、`figure_ref`（论文图表编号，
  照抄 `Fig.2`/`Table 1`/`Eq.3`）、`source`（页码/段落）。
- **figure**：`ref` 编号、`caption` 图注（照抄）、`path` 图片文件（可选，若存在则
  嵌入 PPTX）、`source` 出处。`path` 不存在或 `ref` 缺失时脚本告警（不崩溃），
  应据实补图或记入 `uncertainty`。
- **notes**：讲解备注，**不得重复页面文字**（见 `evidence-rules.md`）。

## 输出（脚本自动生成）

- `deck.pptx` 可编辑演示（文本框 + 演讲者备注 + 页脚 + 页码）；
- `deck.pdf`（LibreOffice 渲染预览）、`preview-1.png`（首页缩略图）；
- `deck.spec.json`、`deck.evidence-map.json`（页→主张/要点/图表→来源 + 反向
  `source_index`）、`deck.change-log.json`（版本 + 修改记录）、
  `deck.manifest.json`（校验告警 + 渲染记录 + 页数）。
- 编辑任务由 `edit_deck.py` 输出 `deck.pptx`（原位改）与 `deck.edit-log.json`
  （逐条 applied / not_found）。
