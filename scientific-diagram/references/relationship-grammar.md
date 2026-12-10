# Relationship grammar (关系 → 图形语法)

The visual encoding must match the scientific meaning. Getting the arrowhead
wrong (activation drawn as inhibition, containment drawn as parallel) is a
hard error, not a cosmetic one. Map each source statement to exactly one
encoding, then re-check the direction against the sentence.

| 来源表述 | `type` | 视觉语法 | 颜色（默认） |
|---|---|---|---|
| activates / promotes / upregulates / induces / 激活 / 促进 / 上调 | `activation` | 实线 + 箭头 →（指向靶标） | 绿 #0a8a3a |
| leads to / causes / results in / 导致 / 引起 | `causal` / `leads_to` | 实线 + 箭头 → | 深灰 #333 |
| becomes / converts to / 转化为 | `conversion` / `becomes` | 实线 + 箭头 →（可加双标注） | 深灰 #333 |
| inhibits / suppresses / downregulates / blocks / 抑制 / 阻断 | `inhibition` | 实线 + T 型短横（—|，落在靶标边界） | 红 #c0392b |
| binds / interacts with / associates / 结合 / 相互作用 | `binding` / `interaction` | 无箭头直线 — | 灰 #666 |
| is part of / consists of / contains / includes / 包含 / 由…组成 / 属于 | （见下） | **嵌套**：用 `groups` 的容器框，不用箭头 | 灰虚线框 |
| precedes / then / next / 先后 / 依次 | `temporal` / `sequence` | 箭头 →（可加步骤序号圆圈） | 深灰 #333 |

## 规则

1. **方向不可逆**：`A activates B` 的箭头从 A 指向 B。句子主语是上游、
   宾语是下游；被动语态、`A is inhibited by B` 要还原成 B ⊣ A 再画。
2. **包含关系用嵌套**：`X contains Y` 画成 X 容器框套住 Y，不是 X→Y 箭头。
   「并列成员」放在同一容器内左右排布，「层级」用容器嵌套表达深度。
3. **因果链保序**：`A→B→C` 沿一条方向展开（左→右或上→下），不要把 C 折回
   A 旁边；层级深度（几步上游/下游）在布局里可读。
4. **时序**：`temporal` 沿时间轴排列，可选步骤序号（① ② ③）。
5. **图例必须与使用的箭头类型一一对应**：图里出现几种箭头，图例就列几种；
   颜色与 `type` 的默认色一致，除非来源材料规定了别的配色。
6. **双向/反馈**：若来源明确说 A 与 B 相互调节，画两条反向箭头，各带来源；
   不要合并成一条无箭头线。

## 校对清单（画完逐条过）

- 每条边：from/to 与句子主语/宾语一致？箭头方向对？
- 每个抑制：是否真的画了 T 型短横而不是箭头？
- 每个包含：是否真的用了容器框而不是箭头？
- 图例项数 == 图中箭头类型数？颜色一一对应？
- 图中每个标签都能在来源材料里找到（逐字或规范化等价）？
