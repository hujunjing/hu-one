# 调用示例（示意）

> 输入/输出为**示意示例**，不是平台正式案例结果；正式案例由平台运行。
> 字段规范见 `references/route-spec-schema.md`，完整命令见 `SKILL.md`。

## 输入（示意）

`/input/case.json`：

```json
{
  "case_id": "demo-1",
  "task": "依据材料B画出装置：原料罐A(2L)→计量泵(10 mL/min)→反应釜(120°C)，
            冷凝回流、废料排出；含并行支路（抽滤/离心同时进行）；并给技术路线分阶段",
  "material": {"pdf": "/input/材料B.pdf"},
  "constraints": {"width_mm": 190, "height_mm": 90, "panel_label": "A"},
  "output_contract": {"figure": "files", "data_map": "files", "uncertainty": "list"}
}
```

## 抽取成 spec（示意，覆盖本 Skill 的能力）

- **接口对齐**：原料罐 `ports:[{id:"out",side:"right"}]`、反应釜 `ports:[{id:"in",
  side:"left"}]`，管路用 `from_port:"out"`/`to_port:"in"` 对齐。
- **装配关系**：`groups` 里 `kind:"assembly"` + `parent`：`反应釜总成 ⊃ 阀组 ⊃ 进料阀/
  放空阀`，`members` 列内部部件。
- **并行支路**：`kind:"fork"` → 并行步骤 `抽滤(step_number:3, step_suffix:"a")`、
  `离心(3, "b")` → `kind:"join"`。
- **数据编码**：原料罐 `value:80` + `color_scale` 编码填充色；管路 `value:10` +
  `width_scale` 编码线宽。
- **方向不明**：某条管路 `confidence:"uncertain"`（渲染为灰虚线）。
- **技术路线**：`kind:"stage"` + `goal` + `methods`/`inputs`/`outputs` +
  `depends_on`（阶段间依赖）+ `members`。

```json
{
  "page": {"width_mm": 190, "height_mm": 90, "dpi": 300, "panel_label": "A"},
  "entities": [
    {"id": "valve_in", "label": "进料阀", "kind": "valve", "x_mm": 14, "y_mm": 26,
     "w_mm": 26, "h_mm": 11, "source": "§1"},
    {"id": "body", "label": "釜体", "kind": "reactor", "shape": "cylinder",
     "x_mm": 52, "y_mm": 22, "w_mm": 28, "h_mm": 30,
     "ports": [{"id": "in", "side": "left"}], "source": "§2"},
    {"id": "fork1", "kind": "fork", "x_mm": 96, "y_mm": 30, "w_mm": 16, "h_mm": 10,
     "source": "§3"},
    {"id": "s3a", "label": "抽滤", "kind": "step", "step_number": 3, "step_suffix": "a",
     "x_mm": 116, "y_mm": 16, "w_mm": 30, "h_mm": 12, "source": "§3"},
    {"id": "s3b", "label": "离心", "kind": "step", "step_number": 3, "step_suffix": "b",
     "x_mm": 116, "y_mm": 48, "w_mm": 30, "h_mm": 12, "source": "§3"},
    {"id": "join1", "kind": "join", "x_mm": 150, "y_mm": 30, "w_mm": 16, "h_mm": 10,
     "source": "§4"}
  ],
  "edges": [
    {"from": "valve_in", "to": "body", "type": "material_flow", "from_port": "out",
     "to_port": "in", "value": 10, "width_scale": {"min": 0, "max": 20, "min_w": 0.6,
     "max_w": 3.0}, "source": "§1"},
    {"from": "body", "to": "fork1", "type": "sequence", "source": "§3"},
    {"from": "fork1", "to": "s3a", "type": "sequence", "source": "§3"},
    {"from": "fork1", "to": "s3b", "type": "sequence", "source": "§3"},
    {"from": "s3a", "to": "join1", "type": "sequence", "source": "§4"},
    {"from": "s3b", "to": "join1", "type": "sequence", "source": "§4"}
  ],
  "groups": [
    {"id": "valve_asm", "label": "阀组", "kind": "assembly", "x_mm": 6, "y_mm": 16,
     "w_mm": 42, "h_mm": 50, "members": ["valve_in"], "parent": "reactor_asm",
     "source": "§1"},
    {"id": "reactor_asm", "label": "反应釜总成", "kind": "assembly", "x_mm": 4,
     "y_mm": 10, "w_mm": 84, "h_mm": 66, "members": ["valve_asm", "body"],
     "source": "§1-2"},
    {"id": "stage1", "label": "阶段一：制备", "kind": "stage", "goal": "得到粗产物",
     "methods": ["抽滤", "离心"], "inputs": ["浆料"], "outputs": ["湿品"],
     "depends_on": [], "x_mm": 92, "y_mm": 4, "w_mm": 96, "h_mm": 80,
     "members": ["fork1", "s3a", "s3b", "join1"], "source": "§3"}
  ],
  "legend": {"x_mm": 2, "y_mm": 2, "w_mm": 40,
             "items": [{"label": "物料", "type": "material_flow"},
                       {"label": "步骤", "type": "sequence"}]}
}
```

## 调用

```bash
python3 /skills/weekly-skill/scripts/make_route.py spec.json \
  --out-dir /app/output --name figure03
```

## 示意输出

`/app/output/`：`figure03.svg`（分层可编辑源：罐体 `cylinder`、端口圆点、装配框、
fork/join 分流合流横条、`3a./3b.` 步骤徽章、灰虚线不确定边、数值编码填充色/线宽）、
`figure03.png`（300 dpi）、`figure03.pdf`（矢量、文字可选）、`figure03.spec.json`、
`figure03.data-map.json`（glyph+`source_index`+值编码+装配/依赖）、`figure03.manifest.json`。

`result.json` 片段：

```json
{
  "case_id": "demo-1",
  "status": "success",
  "result": {"figure": {"svg": "figure03.svg", "png": "figure03.png", "pdf": "figure03.pdf"},
             "data_map": "figure03.data-map.json"},
  "sources": [{"path": "figure03.data-map.json", "note": "每个部件/边→源 §/页码"}],
  "uncertainty": [{"item": "某管路方向", "level": "uncertain", "reason": "材料B 未明示"}],
  "change_record": [{"step": "verify", "detail": "泵流量 10 mL/min 与 §1 一致", "source": "材料B §1"}]
}
```
