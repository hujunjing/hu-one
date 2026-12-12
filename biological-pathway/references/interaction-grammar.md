# Interaction grammar（相互作用 → 图形语法）

`make_pathway.py` 把每种相互作用映射为可区分的箭头/端点/标记/线型。判定
`edge.type` 时以**材料里的原动词**为准，不要凭印象归类。

| type（spec 里用） | 中文 | 视觉 | 颜色 | 标记 |
|-|-|-|-|-|
| `activation` / `promotes` / `upregulates` | 激活/促进/上调 | 实线箭头 → | 绿 #0a8a3a | — |
| `inhibition` / `suppresses` / `downregulates` | 抑制/下调 | T 型短横 ⊣ | 红 #c0392b | — |
| `phosphorylation` | 磷酸化 | 箭头 → | 蓝 #1f6fb2 | **P** |
| `dephosphorylation` | 去磷酸化 | 箭头 → | 蓝 #1f6fb2 | **−P** |
| `ubiquitination` | 泛素化 | 箭头 → | 紫 #8e44ad | **Ub** |
| `deubiquitination` | 去泛素化 | 箭头 → | 紫 #8e44ad | **−Ub** |
| `acetylation` | 乙酰化 | 箭头 → | 棕 #b9770e | **Ac** |
| `methylation` | 甲基化 | 箭头 → | 橄榄 #7d6608 | **Me** |
| `sumoylation` | SUMO 化 | 箭头 → | 深紫 #6c3483 | **SUMO** |
| `glycosylation` | 糖基化 | 箭头 → | 青绿 #117864 | **Glc** |
| `modification` | 修饰（未指定） | 箭头 → | 灰 #666 | **m** |
| `binding` / `interaction` / `undirected` | 结合/相互作用 | 实线 —（无箭头） | 灰 #666 | — |
| `complex_formation` | 形成复合物 | 双线 ‖ | 灰 #666 | — |
| `recruitment` | 募集 | 虚线箭头 ⇢ | 橙 #d68910 | — |
| `transport` / `translocation` | 转运/转位 | 虚线箭头 ⇢ | 青 #17a2b8 | ⇢（transport） |
| `cleavage` | 切割 | 箭头 → | 红 #c0392b | ✂ |
| `conversion` / `becomes` | 转化/变为 | 箭头 → | 灰 #333 | →（conversion） |
| `temporal` / `sequence` | 时序 | 点线箭头 | 灰 #333 | — |
| `causal` / `leads_to` | 因果/导致 | 实线箭头 → | 灰 #333 | — |

## 规则

1. 方向 = 通路上下游，`from` 是上游、`to` 是下游；抑制箭头同样从「执行者」指向
   「被抑制者」。
2. 修饰类（磷酸化/泛素化/乙酰化/甲基化/SUMO/糖基化）一定用**标记**（P/Ub/Ac/…），
   不能只画普通箭头——否则「修饰」与「激活」无法区分。
3. 结合/复合物用无箭头线或双线，**不用箭头**；箭头会误读为方向性调控。
4. 转运/募集用**虚线箭头**，与持续调控的实线区分。
5. 证据不足/不确定的关系在 spec 里标 `confidence: uncertain` 并写入
   `result.json.uncertainty`，不擅自补方向；脚本会把 uncertain 边画成**灰色虚线**，
   仍保留箭头/T 短横/P/Ub 形状以保留相互作用语义，并在 `data-map.json` 里标注。
6. **反馈环**：自动布局会用 DFS 检测闭合回路的边（回边），让主流程保持线性、把反馈
   边画成**弯曲弧线**（如负反馈 SOCS3 ⊣ IKK），避免下游节点被排到上游同层。
7. 图例 `items[].type` 必须与图里用到的 `edge.type` 一一对应（脚本会校验）。
