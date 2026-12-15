# 模板套用规则（母版/版式/占位符/主题）

**判据**：指定模板是否被真实套用——母版、版式、占位符继承关系可查；主题字体与主题色被保留；
不是"把论文粘进自建空白母版"。

## 1. 先读模板，别重建母版

给定模板 `.pptx` 时，先 `python3 scripts/read_template.py <模板.pptx>` 得到
`template_profile`：

- `size`：`{cx, cy, w_in, h_in}` 幻灯片尺寸；
- `fonts`：`{majorFont:{latin,ea}, minorFont:{latin,ea}}` 主题字体；
- `colors`：`{dk1, lt1, accent1..accent6}` 主题色；
- `layouts[]`：每版式 `{name, placeholders:{<type>:{x,y,w,h}, ...}}` 占位符位置。

**禁止**在 `template` 字段里手填一个自编的 `font`/`size` 覆盖模板主题；模板给了就用模板的。

## 2. 版式选择（kind → layout）

| slide kind | 优先选中的版式占位符 |
|-|-|
| `title` | 含 `ctrTitle`（其次 `title`）的版式 |
| `section` | 含 `title` 且无 `body` 的版式 |
| `content`/`figure`/`conclusion`/`backup` | 同时含 `title` 与 `body` 的版式 |

依次回退：含 `body` 的版式 → 含 `title` 的版式 → 第一个版式。选中后 slide 的
`slideN.xml.rels` 必须 `Target="../slideLayouts/slideLayoutM.xml"` 指向该版式，
这是"继承关系真实发生"的可查证据。

## 3. 占位符映射

- 标题 → 版式的 `title`/`ctrTitle` 占位符位置；正文要点 → `body` 占位符位置。
- 生成的文本框带 `<p:ph type="title"/>` / `<p:ph type="body"/>`，同时用该占位符的
  `{x,y,w,h}` 写显式 `a:xfrm`（既继承语义、又保证定位正确）。
- **占位符缺失**：版式无 `title`/`body` 时，用默认安全位置（标题 0.5,0.35，正文
  0.6,1.5）且不加 `ph` 引用；在 `uncertainty` 记录"模板缺 X 占位符，已用安全位置"。

## 4. 主题继承（字体/颜色）

- 母版、版式、主题（`ppt/slideMasters`、`ppt/slideLayouts`、`ppt/theme`、`ppt/media`）
  **整份复制**进输出，不重新生成。
- 标题用 `majorFont`（拉丁 + `ea` 东亚），颜色 `accent1`（无则 `dk1`）。
- 正文用 `minorFont`，颜色 `dk1`；强调/主张用 `accent2`。
- 主题缺 `ea` typeface 时：保留 latin，`ea` 留空交给渲染器回退，并在
  `change_record`/`uncertainty` 写明"模板未指定东亚字体，CJK 由系统回退"。

## 5. 套用命令与复核

```
python3 scripts/make_deck.py deck.spec.json --out-dir out --name deck \
  --template <模板.pptx>
```

复核（三项都要过）：
1. `read_template.py` 输出的布局在输出 `deck.pptx` 里仍存在（母版/版式/主题未被替换）；
2. 每页 `slideN.xml.rels` 指向模板对应版式；
3. 页面 `a:rPr` 的 `latin typeface` 与 `srgbClr` 来自模板主题（不是默认 Arial/1F4E79）。

**不套模板时**（题面只给论文、无模板）：`make_deck.py` 不带 `--template`，用内置
16:9 母版，仍要写明"无模板可套"这一事实。
