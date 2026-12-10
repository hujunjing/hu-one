# Style presets

`make_chart.py` 内置三套可复用期刊样式（`style` 字段选名或内联覆盖）。样式把
字号、线宽、配色、边距规则化，改 `style` 即整套重排，不做一次性手工调整。

| key | nature | cell | aaas | 含义 |
|-|-|-|-|-|
| `base_pt` | 7.0 | 6.5 | 7.5 | 正文字号 |
| `line_pt` | 0.7 | 0.5 | 0.8 | 轴/框线宽 |
| `tick_pt` | 0.7 | 0.5 | 0.8 | 刻度线宽 |
| `tick_len` | 1.8 | 1.6 | 2.0 | 刻度长度(pt) |
| `left_mm` | 16 | 15 | 17 | 左留白 |
| `right_mm` | 4 | 4 | 4 | 右留白 |
| `top_mm` | 5 | 4 | 5 | 上留白 |
| `bottom_mm` | 12 | 11 | 13 | 下留白 |
| `palette` | 蓝橙绿红紫… | 色盲友好(蓝橙绿紫青) | 蓝红绿紫橙 |

内联覆盖示例：

```json
"style": {"base_pt": 8, "line_pt": 1.0, "palette": ["#000000", "#666666"]}
```

## 配色原则

- 分类色用可区分、色盲友好的配色；避免仅靠红绿区分。
- 单系列可用灰度或单一强调色；显著性/误差线用中性色（`#333`）。

## 字体与 CJK

默认字体链 `Noto Sans CJK SC, DejaVu Sans, sans-serif`。运行时脚本自动发现
已安装 CJK 字体（`fc-match` 或 matplotlib 字体清单）并注册；中文/希腊字母按
该字体渲染，缺字会以 `□` 显示并被导出检查暴露。若环境无 CJK 字体，把中文
标签改为英文并如实记录。

## 导出预设（脚本固定）

- SVG：`svg.fonttype=none` → 文字保持 `<text>` 可编辑、可选；
- PDF：`pdf.fonttype=42` → TrueType 嵌入、文字可选；
- PNG：`dpi=300`、RGB/RGBA、尺寸 = `mm/25.4×dpi`；
- 图例无框、字号 0.85×base；轴刻度字号 0.9×base。
