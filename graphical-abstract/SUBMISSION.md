# SUBMISSION — 科研图形摘要（Graphical Abstract）Skill

## 好任务：解决什么真实问题，为什么值得做

图形摘要是论文、基金与汇报里「最容易被快速浏览、也最容易被误读」的一页：要在
单页内把研究问题、方法路线、核心结果和结论压缩成一套自洽的视觉语言，同时又能回
到原始数据、机制描述和实验记录逐项核对。

现有 AI Agent/工具的通病不是「画不出来」，而是画出来的图进不了科研流程：把研究
描述里的名词平铺成一张热闹信息图，实体张冠李戴、因果方向相反、图例颜色与数据
编码对不上；同一材料两次运行得到两套完全不同的版式；只留一张 PNG，说不清某个
箭头、分组色、数值标签从何而来；图中数字在来源里查不到；画布溢出/字号过小/
字体被替换后只能整张重画。

本课题聚焦**研究问题—方法—核心结果—结论的单页视觉摘要**，对应组织方修订的
`graphical_abstract` 工作单。判据看三件事：图中每个实体、关系与数值能否追到来源；
同样输入能否稳定复现结构一致的图稿；交付的是不是可继续编辑的源文件而非位图。本
课题不负责正文写作、统计分析与实验方案设计。

## 好作品：方案怎么用，关键流程与适用条件

**交付物是一个 Skill（`SKILL.md` + 文本资源）。** 平台装到 `/skills/weekly-skill`，
用官方 DeepSeek Harness 在 3 个固定案例上运行；输入 `/input/case.json` +
`/input/task.md` + 材料，结果写入 `/app/output/`。

**关键流程（见 `SKILL.md`）**：

1. **读契约（硬性第一步）**：取 `case_id`、材料路径、图面约束，并**逐字段记录
   `output_contract`**（`result.json` 里必须原样出现，不重名、不遗漏）。
2. **读材料**：抽取「问题/方法/结果/结论」主线 → 面板要点映射；实体（分子/细胞/
   组织/材料/器件/样本）与层级；关系与方向；数据编码（值+单位+来源）；**严禁复制
   Skill 内示例内容**，每个实体/边/数值必须来自实际材料。
3. **建 spec**：从 Skill 提供的最小骨架填空（不从零写）；`panels` 按 `order` 1..N
   排阅读顺序 + `points` 要点 + `members`；实体 `kind` 定形状 + 至少一个核心结果
   `value`+`color_scale`/`size_scale` 编码；边 `type`+方向；`legend`+`colorbar`
   与图面一致。
4. **画前逐句核对**：每个实体/边/数值能定位到材料句子（方向不反、数值有单位），
   四要素齐全、色觉/灰度安全，定位不到就进 `uncertainty` 或图注。
5. **生成**：`make_abstract.py` 读 spec → 分层可编辑 SVG（`<text>` 可选、
   `data-source`/`data-kind`/`data-panel`）→ 300dpi PNG + 矢量 PDF + `spec.json`
   + **`data-map.json`（glyph↔source 双向 + 值编码）** + `manifest.json`。
6. **复核**：看 `validation_warnings` 与 PNG，`pdftotext` 验文字可选、`pdffonts`
   验字体嵌入。
7. **产出**：`result.json`（`case_id`+全部契约字段原样+`status`/`sources`/
   `uncertainty`/`change_record` 防御性补充）。

**输入/输出**：输入为研究材料 + 图面约束；输出为可编辑源 + 导出件 + 源映射 +
结构化结果。

**适用条件**：单页图形摘要（问题/方法/结果/结论 + 实体层级 + 数据编码 + 图例）。
**限制**：不做正文写作、统计分析、实验设计；实体/关系/数值抽取由 Agent 完成
（Skill 强制溯源），缺失即如实报。

**资源**：`make_abstract.py` 无第三方依赖，可独立复用；`abstract-spec-schema.md`、
`entity-rules.md`、`encoding-rules.md`、`export-checklist.md` 是可复用的
schema/实体规范/编码规范/导出清单；`examples/example.md` 是标注为示例的最小示例。

## 好效果：有无对比，效果如何

**机制性增益**（相对「基础 Agent 直接画图/套位图」）：

| 维度 | 基础 Agent | 加载本 Skill |
|---|---|---|
| 四要素主线 | 名词平铺、无「问题→方法→结果→结论」结构 | `panels`+`order` 强制阅读顺序 + `points` 要点 |
| 实体层级 | 分子/细胞/组织混成同一种框 | `kind`→形状（分子圆/细胞椭圆/器件双边框…） |
| 关系方向 | 因果反向、箭头随意 | `type`+`from/to` 方向 + 未知类型告警 |
| 数据编码 | 数值只写文字 | `value`→色/大小/线宽 + `value_source` + colorbar |
| 色觉/灰度 | 红绿不区分 | `colorblind_safe`/`grayscale` 调色板，`sequential` 告警 |
| 图例自洽 | 缺图例或与配色不符 | 图例↔类型一一对应 + colorbar↔色阶一致（脚本校验） |
| 可编辑性 | 位图/文字转曲 | 分层 SVG `<text>` 可选、每图元 `data-source` |
| 可复核 | 无法回溯 | `data-map.json` + `source_index` + 值来源 |

**可复现证据**：`make_abstract.py` 已在本地用一条「缺氧肿瘤→载药纳米粒→渗透加深→
抑瘤」的图形摘要实测：四面板（研究问题/方法/核心结果/结论）按 `order` 从左到右、
实体按 `kind` 分形状（组织圆角框/纳米粒双边框/药物圆/细胞椭圆）、`value`→填充色
（`colorblind_safe` 蓝序）、图例含色阶渐变条+单位（`0→1 a.u.`）、因果/流向箭头、
`data-map.json`（14 图元全带 source + `source_index` + `value_source`）、300 dpi
PNG + 文字可选 PDF（`pdftotext` 可抽出中文与单位）；`validate_spec` 能检出悬空边/
重复 id/未知类型/未知 kind/`value` 无 scale/面板 order 不连续/图例缺项/`sequential`
调色板色觉告警。正式三个案例由平台运行、做基础 Agent/Skill Agent 公平对照与评分，
本提交不伪造分数、不预置答案。

**诚实的边界**：正文写作、统计与实验逻辑由相邻课题负责；实体歧义/方向缺失/数值
缺来源时如实标 `uncertain`，不擅自补实体、方向或数值。
