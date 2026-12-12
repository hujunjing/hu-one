# 数据编码与图例规则（视觉通道 → 数据）

图形摘要的核心结果必须用**视觉通道**表达，且图例、色阶、单位与原始数据一一对应。
「数据编码」不是把数字写成文字标签，而是把数值映射进颜色、大小、长度、面积或亮度。

## 支持的编码

- **value → 填充色**：实体 `value` + `color_scale {min,max,low,high}`，脚本线性
  插值（`low` 色 → `high` 色）。用于表达量、评分、显著性、浓度等。
- **value → 节点大小**：实体 `value` + `size_scale {min,max,min_scale,max_scale}`，
  缩放因子作用于 `w_mm/h_mm`（在自动布局前生效，避免重叠）。
- **value → 线宽**：边 `value` + `width_scale {min,max,min_w,max_w}`，用于作用强度、
  通量、证据强度。
- **分组形状**：实体 `kind` 决定形状（分子圆/细胞椭圆/器件双边框…），用于区分
  层级而非数值。

## 色觉差异与灰度打印（方向 3 重点）

`encoding.palette` 三档：

| palette | 用途 | low → high |
|-|-|-|
| `colorblind_safe`（默认） | 红绿色盲友好、灰度可辨 | `#f7fbff → #08519c`（蓝序） |
| `grayscale` | 仅黑白印刷 | `#ffffff → #252525` |
| `sequential` | 默认红热（**不**色觉友好） | `#fff5f0 → #cb181d` |

- 无特殊要求一律用 `colorblind_safe`；脚本对 `sequential` 发「可能不色觉/灰度安全」
  的告警。
- 实体 `color_scale` 显式给的 `low/high` 优先于 palette；图例 `colorbar` 的
  `low/high` 必须与实体色阶一致，`min/max/unit` 与原始数据一致（脚本画渐变条 +
  单位刻度，`data-map` 记录比例尺与 `value_source`）。
- **不要**用「红↔绿」表达同一连续量的两端（色盲不可分）；改用蓝↔橙或明度差异。

## 图例自洽

- `legend.items[].type` 与图内 `edge.type` 一一对应（缺项/多余告警）。
- `legend.colorbar` 与实体 `color_scale` 的 `min/max/low/high` 一致，单位写清。
- 任何颜色/大小/线宽编码都要能在 `data-map.json` 里找到 `value` + `value_source`，
  否则等于「查不到来源」。
