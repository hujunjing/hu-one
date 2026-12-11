# Connection grammar（连接 / 流向 → 图形语法）

`make_route.py` 把每种连接映射为可区分的箭头/线型/颜色。判定 `edge.type` 以
**材料里的原意**为准，不要凭印象归类。

| type（spec 里用） | 含义 | 视觉 | 颜色 | 线型 |
|-|-|-|-|-|
| `material_flow` / `flow` | 物料/样品流向 | 实线箭头 → | 深蓝 #1f4e79 | 实线 |
| `sequence` / `next` | 步骤/阶段先后 | 实线箭头 → | 灰 #333 | 实线 |
| `energy_flow` / `heat_flow` | 能量/热流 | 虚线箭头 ⇢ | 橙 #d68910 | 虚线 |
| `information_flow` / `control` / `signal` | 信息/控制信号 | 点线箭头 ⇢ | 蓝 #1f6fb2 | 点线 |
| `reflux` / `recycle` | 回流/循环回流 | 弯曲回箭头 ↺ | 青绿 #117864 | 虚线 |
| `split` | 分流 | 实线箭头 →（分叉） | 深蓝 #1f4e79 | 实线 |
| `merge` | 合流 | 实线箭头 →（汇合） | 深蓝 #1f4e79 | 实线 |
| `waste` / `discharge` | 废料/排放出口 | 虚线箭头 → 废料端 | 红 #c0392b | 虚线 |
| `causal` / `leads_to` | 因果/导致 | 实线箭头 → | 灰 #333 | 实线 |
| `undirected` | 无方向连接 | 实线 —（无箭头） | 灰 #666 | 实线 |

## 规则

1. 方向 = 物料的真实走向，`from` 上游、`to` 下游；**箭头指反/跳过一步会改变原材料
   的意思**。回流/循环是回指上游的边，用 `reflux`/`recycle` 表达。
2. 三类流用线型区分：物料实线、能量虚线、信息/控制点线；不要全画成一条实线。
3. 分流/合流用 `split`/`merge` 标注，保留分支节点，不要合并成一条边。
4. 废料/排放画成指向废料端（sink）的红色虚线，不要画成断头箭头。
5. 步骤顺序用 `sequence`，编号靠实体的 `step_number`，编号与正文逐条对照。
6. 证据不足/方向不明的连接标 `confidence: uncertain` 并写入
   `result.json.uncertainty`，不擅自补方向。
7. 图例 `items[].type` 必须与图里用到的 `edge.type` 一一对应（脚本会校验）。