# SUBMISSION — 实验装置图与技术路线图 Skill

## 好任务：解决什么真实问题，为什么值得做

科研人员在写实验方案、组会汇报、基金申请和论文方法部分时，要把「装置怎么搭、步骤
怎么走、物料从哪来到哪去、技术路线分几个阶段」画成一张别人能看懂的图。这类图不是
装饰：装置图的每个部件、每条管路、每个箭头都对应真实的实验条件，错一个连接方向、
漏一个关键单元，读者对整套方案的理解就会偏。

现有 AI Agent 与绘图工具的常见问题不是画不出来，而是画得「像」却不对：部件名称与
输入材料对不上，管路连接被凭空补齐，材料流向箭头反向，步骤编号与正文顺序错位，
图例颜色与图形不一致；交付物往往只有一张栅格截图，没有可编辑源文件，字体未嵌入
导致导出后中文变成方框，评审想改一个标注都得重画。

本课题聚焦**实验装置、步骤顺序、材料流向和技术路线的清晰表达**，对应组织方修订的
`apparatus_and_technical_route` 工作单；不负责数据分析与数值拟合，不判断实验方案本身
的科学合理性，也不负责论文排版与投稿格式。判据不看图画得多漂亮，而看三件事：图上
每个实体能否追溯到输入材料；实体之间的连接与先后顺序是否成立；交付物能否被别人
打开、修改并复跑出同一张图。

## 好作品：方案怎么用，关键流程与适用条件

**交付物是一个 Skill（`SKILL.md` + 文本资源）。** 平台装到 `/skills/weekly-skill`，
用官方 DeepSeek Harness 在 3 个固定案例上运行；输入 `/input/case.json` +
`/input/task.md` + 材料，结果写入 `/app/output/`。

**关键流程（见 `SKILL.md`）**：

1. **读契约**：取 `case_id`、材料路径、图面约束、`output_contract`。
2. **读材料**：抽取部件与接口（名称/数量/接口对齐、**装配层次**）、参数（流量/温度/
   体积/压力，仅材料出现的数值）、流向（物料/能量/信息）、步骤（按正文顺序编号，
   保留**并行支路**与终止条件）与阶段里程碑（含**方法/输入输出/相互依赖**）。
3. **建 spec**：部件用 `kind`+`shape`（罐体 `cylinder`、里程碑 `diamond`、步骤
   `step_number`），接口用 `ports` + 边的 `from_port`/`to_port` 对齐；装配层次用
   `groups` 的 `kind: assembly` + `parent` 嵌套；并行支路用 `kind: fork/join` +
   `step_suffix`（`3a`/`3b`）；每条边用 `type`（对照 `references/connection-grammar.md`）
   +`source`+方向，方向不明标 `confidence: uncertain`；数值用 `value`+`color_scale`/
   `width_scale` 编码成色/线宽；技术路线阶段用 `groups` 的 `kind: stage` + `goal` +
   `methods`/`inputs`/`outputs`/`depends_on` + `members`；图例与用到的流向类型一一对应。
4. **画前核对**：部件名/数量/接口对齐、参数有来源、箭头不反向、物料实线/能量虚线/
   信息点线、回流用 `reflux`（弯曲回箭头）、废料指向 sink、步骤编号逐条对照、无
   self-loop。
5. **生成**：`make_route.py` 读 spec → 分层可编辑 SVG（`<text>` 可选、
   `data-source`/`data-kind`/`data-port` 每图元）→ 300dpi PNG + 矢量 PDF +
   `spec.json` + **`data-map.json`（glyph↔source 双向 + 值/编码/装配/依赖）** +
   `manifest.json`（校验+导出检查）。
6. **复核**：看 `validation_warnings` 与 PNG，`pdftotext` 验文字可选。
7. **产出**：`result.json`（`case_id`+全部契约字段+`status`/`sources`/
   `uncertainty`/`change_record`）。

**输入/输出**：输入为装置清单/方法段落/工艺描述/研究内容 + 图面约束；输出为可编辑
源 + 导出件 + 源映射 + 结构化结果。

**适用条件**：装置流程图（部件+管路+回流+废料）、带编号的操作步骤流程图、分阶段
带里程碑的技术路线图。**限制**：不做数据拟合、不评判实验合理性、不做期刊排版；
部件/流向/步骤抽取由 Agent 完成（Skill 强制溯源），缺失（参数未给/方向不明）即
如实报。

**资源**：`make_route.py` 无第三方依赖可独立复用；`connection-grammar.md`、
`component-rules.md`、`route-spec-schema.md`、`export-checklist.md` 是可复用的
连接语法/部件规范/schema/校验清单；`examples/example.md` 是覆盖接口/装配/并行/依赖
的当前示例（标注为示意）。

## 好效果：有无对比，效果如何

**机制性增益**（相对「基础 Agent 直接画图/套位图」）：

| 维度 | 基础 Agent | 加载本 Skill |
|---|---|---|
| 部件与接口 | 名称/数量对不上、同类部件不分 | `kind`+`shape`+编号区分、`ports` 接口对齐、参数进节点 |
| 装配关系 | 部件平铺、层次丢失 | `assembly`+`parent` 表达部件→子单元→整机嵌套 |
| 流向语义 | 全画实线箭头、回流/废料不分 | 物料实线/能量虚线/信息点线/回流弯曲/废料虚线；方向不明灰虚线 |
| 方向与步骤 | 箭头反向、步骤编号错位、并行混作一串 | 上游→下游、`step_number` 逐条对照、`fork/join`+`step_suffix` 显式并行 |
| 技术路线 | 阶段并列罗列、依赖不清 | `stage`+`goal`+`methods`/`inputs`/`outputs`+`depends_on` 体现推进 |
| 数据编码 | 数值只写文字 | `value`→填充色、`value`→线宽，比例尺入 `data-map` |
| 图例一致性 | 缺图例或与配色不符 | 图例↔用到流向类型一一对应（脚本校验） |
| 可编辑性 | 栅格截图/文字转曲 | 分层 SVG `<text>` 可选、每图元 `data-source` |
| 可复核 | 无法回溯 | `data-map.json` + `source_index` 双向映射 |

**可复现证据**：`make_route.py` 已在本地用多类 spec 实测——① 装置流程「原料罐A
(cylinder, 容量2L)→计量泵(10 mL/min)→反应釜(120°C) + 冷凝回流 + 废料」：分层 SVG
（罐体圆柱、回流弯曲箭头、废料虚线、参数小字）、300 dpi PNG、文字可选 PDF；② 装配
嵌套「反应釜总成 ⊃ 阀组 ⊃ 进料阀/放空阀」+ 并行支路「fork→3a/3b→join→4」+ 阶段
`depends_on`：父装配框先画、fork/join 分流合流横条、`3a./3b.` 编号、依赖关系可读；
③ 数据编码「`value`→填充色、`value`→线宽」在 `data-map.json` 记录比例尺；④ 不确定
方向「`confidence: uncertain`→灰虚线」。`validate_spec` 能检出悬空边/self-loop/重复
步骤号/未知流向类型/图例缺项/fork-join 分支不足/装配 parent 环/阶段依赖环。正式三个
案例由平台运行、做基础 Agent/Skill Agent 公平对照与评分，本提交不伪造分数、不预置
答案。

**诚实的边界**：数据分析与数值拟合由相邻课题负责；参数缺失/方向不明/接口冲突时
如实标 `uncertain`/`not_reported`，不擅自补部件、方向或数值。