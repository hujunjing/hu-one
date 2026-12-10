# Minimal call example (illustrative)

> 输入/输出为**示意示例**，不是平台正式案例结果；正式案例由平台运行，不要当作
> 已打分的答案。

## 输入（示意）

`/input/case.json`：

```json
{
  "case_id": "demo-1",
  "task": "用材料A表1画出 WT/KO 在 0/6/12/24h 的相对表达量柱状图（误差线为SEM，n=6），并标注 12h vs 24h 的显著性",
  "material": {"table": "/input/材料A_table1.csv"},
  "constraints": {"kind": "bar", "width_mm": 89, "height_mm": 70, "style": "nature",
                  "panel_label": "A"},
  "output_contract": {"figure": "files", "data_map": "files", "uncertainty": "list"}
}
```

## 抽取成 spec（示意，每项带来源）

```json
{"case_id":"demo-1","page":{"width_mm":89,"height_mm":70,"dpi":300,"panel_label":"A"},
 "style":"nature",
 "chart":{"kind":"bar","x_label":"Time (h)","y_label":"Relative expression (a.u.)",
  "categories":["0","6","12","24"],
  "series":[
   {"label":"WT","values":[1.0,1.5,2.1,3.0],"errors":[0.1,0.2,0.15,0.25],
    "error_kind":"SEM","n":6,"source":"材料A表1 列WT 行1-4"},
   {"label":"KO","values":[1.0,1.2,1.1,0.8],"errors":[0.1,0.15,0.2,0.2],
    "error_kind":"SEM","n":6,"source":"材料A表1 列KO 行1-4"}],
  "significance":[{"between":[2,3],"p":0.004,"stars":"**","source":"材料A §2.3"}]}}
```

## 调用

```bash
python3 /skills/weekly-skill/scripts/make_chart.py spec.json \
  --out-dir /app/output --name figure03
```

## 示意输出

`/app/output/`：`figure03.svg`（可编辑源）、`figure03.png`（300 dpi）、
`figure03.pdf`（矢量、文字可选）、`figure03.spec.json`、`figure03.data-map.json`
（图元↔源字段映射）、`figure03.manifest.json`（导出检查+校验警告）。

`result.json` 片段：

```json
{
  "case_id": "demo-1",
  "status": "success",
  "result": {
    "figure": {"svg": "figure03.svg", "png": "figure03.png", "pdf": "figure03.pdf"},
    "data_map": "figure03.data-map.json"
  },
  "sources": [{"path": "figure03.data-map.json", "note": "每个图元→源字段/行"}],
  "uncertainty": [],
  "change_record": [
    {"step": "verify", "detail": "WT 24h=3.0、KO 24h=0.8 与表1一致", "source": "材料A表1"}
  ]
}
```

说明：本示例 `uncertainty` 为空只因它是示意；真实运行通常非空。

## 编辑（保留来源）示例

编辑不改源文件，而是改 spec 后重跑，未变图元保留原 `source`，改动进
`change_record`：

1. 读已有 `figure03.spec.json`；
2. 只改需要变的字段，例如把 KO 24h 从 `0.8` 改成 `0.9`，并更新该 series 的
   `source` 为「材料A表1 修订版 列KO 行4」；
3. 重跑 `make_chart.py figure03.spec.json --out-dir /app/output --name figure03`；
4. 在 `result.json` 写：

```json
{
  "change_record": [
    {"step": "edit", "target": "series KO / category 24h",
     "before": 0.8, "after": 0.9,
     "source": "材料A表1 修订版 列KO 行4",
     "reason": "源数据修订"},
    {"step": "preserve", "detail": "其余 7 个图元未变，source 不变",
     "source": "figure03.data-map.json"}
  ]
}
```

原则：**只改被要求的字段；未变图元不重写 `source`；每次改动留 before/after 与来源。**

