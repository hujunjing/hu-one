# Chart spec schema

`make_chart.py` 的输入是一个 JSON spec；它是唯一事实来源，`figureNN.spec.json`
是它的规范化副本。每个 `series` 与每个 `significance` 条目都必须带 `source`。

## 单图（bar / line / scatter / box / heatmap）

```json
{
  "case_id": "case-1",
  "material": {"path": "材料X_table1.csv", "sha256": "可选的源文件哈希（sha256sum）"},
  "page": {"width_mm": 89, "height_mm": 70, "dpi": 300, "panel_label": "A"},
  "style": "nature",
  "chart": {
    "kind": "bar",
    "x_label": "Time (h)",
    "y_label": "Relative expression (a.u.)",
    "categories": ["0", "6", "12", "24"],
    "series": [
      {"label": "WT", "values": [1.0, 1.5, 2.1, 3.0],
       "errors": [0.1, 0.2, 0.15, 0.25], "error_kind": "SEM", "n": 6,
       "source": "材料X 表1 列'WT' 行1-4"},
      {"label": "KO", "values": [1.0, 1.2, 1.1, 0.8],
       "errors": [0.1, 0.15, 0.2, 0.2], "error_kind": "SEM", "n": 6,
       "color": "#dd8452", "source": "材料X 表1 列'KO' 行1-4"}
    ],
    "significance": [
      {"between": [2, 3], "p": 0.004, "stars": "**", "source": "材料X §2.3"}
    ]
  }
}
```

## 各图型字段

| kind | 必需字段 | 可选字段 |
|-|-|-|
| `bar` | `categories`, `series[].values` | `errors`, `error_kind`, `n`, `significance` |
| `line` | `series[].values` | `x_values`(数值 x), `categories`(分类刻度), `errors`, `marker`, `n` |
| `scatter` | `series[].x`, `series[].y` | `size`(点大小), `n` |
| `box` | `series[].values`(原始数据) 或 `series[].stats`(min,q1,median,q3,max 五元组) | `n` |
| `heatmap` | `matrix`(2D), `color_label`(色阶含义/单位) | `x_labels`, `y_labels`, `vmin`, `vmax`, `cmap` |
| `pie` | `values`, `labels` | `sources`(每扇区来源), `autopct`, `startangle` |

通用可选：`series[].color`、`series[].source`、`legend_loc`、
`significance[]`（`between` 是分类下标、`p` 或 `stars`、`source`）、
`y_scale`/`x_scale`（`"log"` 对数轴，脚本会对非正值告警）、
`rotate_labels`（分类标签旋转度数，长标签自动 45°）、
`series[].xerr`/`yerr`（散点误差线）。

## 多面板

```json
{
  "page": {"width_mm": 174, "height_mm": 80, "dpi": 300},
  "style": "nature",
  "ncols": 2,
  "panels": [
    {"kind": "bar", "panel_label": "A", "x_label": "Group", "y_label": "Level (ng/mL)",
     "categories": ["Ctrl", "Trt"],
     "series": [{"label": "n=5", "values": [2.1, 3.4], "errors": [0.2, 0.3],
                 "error_kind": "SD", "n": 5, "source": "表1"}]},
    {"kind": "scatter", "panel_label": "B", "x_label": "A (a.u.)", "y_label": "B (a.u.)",
     "series": [{"label": "rpts", "x": [1,2,3,4], "y": [1.1,2.0,3.1,4.2], "source": "表2"}]}
  ]
}
```

## 规则

- 数值、误差、四分位、p 值、样本量**按源数据原样绘制**，不做统计计算；
  不推断、不补造缺失值。箱线图若传原始 `values`，分位数由 matplotlib 用默认
  1.5-IQR 方法算出并写回 `data-map.json` 的 `quartiles`（描述性统计，非推断）。
- 单位写在轴标签括号里（`(ng/mL)`）；量级（μ/m/n）必须与源数据一致。
- `source` 用「文件 + 表/图 + 字段 + 行/单元」格式，支持回溯到具体单元格。
- `material.path`（+可选 `sha256`）记录源数据版本，保证可重跑、可核验。
- `style` 见 `style-presets.md`；内联 dict 覆盖预设键。

## 输出（脚本自动生成）

- `figureNN.svg` 可编辑源；`figureNN.png` 300 dpi；`figureNN.pdf` 矢量；
- `figureNN.spec.json` 规范化 spec；`figureNN.data-map.json` 图元↔源映射
  （`glyphs`：每个图元带 `source` 与 `encoding`；`source_index`：源→图元 id 反向
  索引，双向可核验）;
- `figureNN.manifest.json` 渲染器 + 导出检查 + `validation_warnings`。
