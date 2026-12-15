# 学术汇报内容组织（按听众与时长）— 提交说明

## 好任务

科研人员要把同一份研究材料反复"翻译"成不同场次的汇报：组会讲方法与进度、答辩讲创新
点与边界、评审讲结论与证据强度。难点不是把论文压缩，而是**取舍与重排**——听众先验、
时长、页数共同约束着"哪些内容上页、按什么顺序讲、每页留哪句话、结论说多强"。现有
Agent 的典型失败：把摘要和 Results 逐段搬成页面、页数与时长脱节、图表与页内结论不
对应、结论强度与证据不匹配、被追问时毫无准备。

本作品针对这个可检查的问题提供可运行 Skill：把**报告目标、听众、时长**转成内容取舍
决策，并做好**问答准备**，最终交付可讲、可溯源、可复核的汇报。

## 好作品

Skill 名为 `academic-talk-organize`，纯 Python 标准库（零依赖），三个脚本 + 规则文档：

- `scripts/make_deck.py`：`deck.json` → 可编辑 `.pptx`（真文本框 + 演讲者备注 + 页脚
  + 页码 + **`[证据：强/中/弱]` 标签** + **`备用 ·` 备用页标记**，16:9/4:3/16:10），
  LibreOffice 渲染 PDF/PNG，写页级证据映射（含 `goal`/`audience`/`qna` + 反向索引）、
  change-log、manifest。输出逐字节确定。
- `scripts/read_deck.py`：读任意 `.pptx`，抽取每页标题/要点/备注/是否有图/尺寸。
- `scripts/edit_deck.py`：`edit.json` → 对起始 deck **原位**编辑（文本替换/备注替换/
  插图），母版/版式/未改页面 XML 内容逐字节保留，渲染预览 + edit-log。

核心方法在 `references/`：
- `audience-duration-rules.md`：`goal`/`audience`/`time_min` → 背景比例、术语深度、
  证据深度、结论强度、页数分配的决策表；
- `qna-rules.md`：证据强度 `强/中/弱` 标注 + 问答准备（预判机制/数据/对照/局限追问，
  回答口径 + 可引用页 + 备用页）；
- `narrative-rules.md` / `evidence-rules.md` / `slide-rules.md` / `export-checklist.md`。

调用流程见 `SKILL.md` 与 `examples/example.md`。每个案例输出 `result.json`，含
`case_id`、全部 `output_contract` 字段、`result`/`sources`/`uncertainty`/`change_record`
与诚实状态。

## 好效果

可核验的增益与记录：

- **可复核取舍**：每个「上页/进备注/删除」决策在页面 `notes` 或 `change_record` 写清
  理由，页级 `source` 保留论文定位，评审可回到原文核对取舍是否合理；
- **听众/时长适配**：`goal`/`audience`/`time_min` 是脚本强制校验字段，缺失告警；
  每页主张带 `evidence` 强度标签，结论措辞与证据强度绑定（`弱` 不写"证明"）；
- **问答准备**：`qna` 清单 + 备用页，被追问时口径一致、可回到出处；
- **可复跑**：同一 spec/edit 两次运行逐字节相同；编辑只改指定页，母版与未改页面内容
  不变，改后 PPTX 经 LibreOffice 打开渲染。

适用边界：生成走本 Skill 自带最小母版（尺寸/字体/页脚可指定，主题色固定）；编辑走
原位改、不支持增删页；插图限 png/jpg/jpeg/gif/bmp。证据强度与问答口径由 Agent 按
论文原文与 `qna-rules.md` 标注，脚本只渲染与校验，不做科学判断。
