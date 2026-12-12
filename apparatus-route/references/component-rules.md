# 部件与步骤规则（装置/流程图实体）

画错部件名、数量或步骤编号 = 给出错误方案。抽取时按此归一，并在 `spec` 保留来源。

## 部件（entity 的 kind）

| kind | 例 | `shape` |
|-|-|-|
| `vessel` / `tank` | 原料罐、储罐、反应釜 | `cylinder` |
| `reactor` | 反应釜、流化床 | `cylinder` 或 box |
| `pump` | 计量泵、蠕动泵 | box |
| `valve` | 阀门、三通阀 | box |
| `column` | 色谱柱、冷凝器、精馏塔 | box（竖长） |
| `sensor` / `instrument` | 压力计、流量计、色谱仪 | box |
| `heater` / `cooler` / `condenser` | 加热器、冷却器、冷凝器 | box |
| `separator` / `filter` / `mixer` | 分离器、过滤器、混合器 | box |
| `step` | 操作步骤 | box + `step_number` 徽章 |
| `milestone` | 阶段里程碑 | `diamond` |
| `decision` | 判断/终止条件分支 | `diamond`（≥2 条出口边） |
| `start` / `end` / `termination` | 开始/结束/终止 | box（**双边框**） |
| `waste` | 废料/排放出口（sink） | box |
| `stage` | 技术路线阶段 | 用 `groups` 的 `kind: stage` |

## 同类部件区分

- 多个同型部件用不同 `id` 且 `label` 带编号/位置：`原料罐 A`、`原料罐 B`，不要两个
  节点都叫「原料罐」。
- 数量与材料一致：材料写「两个并联反应器」就画两个 `reactor` 节点，不合并成一个。

## 参数（params）

- 部件参数写 `params: [{key, value, source}]`，如 `{key:"流量", value:"10 mL/min",
  source:"§1"}`；只写材料里出现的数值，不编造。
- 参数与部件绑定，放在部件节点内小字；图例不用重复列参数。

## 步骤（step_number）

- 按**正文顺序**编号 1..N，编号一条边一个箭头前进；并行支路可同号或标 `3a/3b`（用
  `label` 区分，`step_number` 用 3）。
- 循环/回流是回指边的 `reflux`/`recycle`，不是新步骤。
- 判断节点用 `kind: decision`（菱形），出口边标「是/否」；结束/终止用 `kind: end`/
  `termination`（双边框）。
- 编号与正文逐条对照；脚本会检出 `step_number` 重复/缺失、self-loop、decision 少于
  2 条出口、end/termination 有出口、`waste` 边指向非 sink 等。

## 阶段输入输出（groups kind=stage）

- `goal` 写阶段目标；`inputs` / `outputs` 用字符串列表写本阶段的输入与输出（材料里
  有则写，没有就留空），渲染在阶段框内小字，让读者看出推进关系而非并列罗列。

## 来源与诚实

- `source` 记录出处（材料 §/页/原句）；关键数值（流量/温度/体积）必须有来源。
- 材料里数量/方向/参数缺失或矛盾时，标 `uncertain`/`not_reported`，写入
  `result.json.uncertainty`，**不要**自行补。