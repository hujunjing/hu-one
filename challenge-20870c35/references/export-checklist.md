# 导出自查清单

交付前逐条核对（`manifest.json` 记录渲染结果，最终判断看实际文件）：

- [ ] `deck.pptx` 是合法可编辑演示：LibreOffice/PowerPoint 能打开，文本框与备注
      可逐页编辑，不是整页图片。
- [ ] `deck.pdf` 由 LibreOffice 渲染，`pdftotext` 能抽出标题/要点/页脚/页码（中文
      无方框）。
- [ ] `preview-*.png` 首页缩略图存在，肉眼可读、无溢出、无重叠。
- [ ] 页数 ≤ `max_slides`；主线五段（问题/方法/结果/结论/局限）齐全。
- [ ] `deck.evidence-map.json`：每页有 `source`，有 `figure_ref` 的要点有来源，
      `source_index` 反向索引完整。
- [ ] 备注与页面文字不重复；每个数字/单位在论文里可回溯。
- [ ] 页脚 + 页码渲染正确；不覆盖题给模板的配色/页脚。
- [ ] 文件数 ≤50、单文件 ≤500KB、总量 ≤2MB、无 symlink、无任何密钥/token。
- [ ] 字体：默认 Arial，CJK 由渲染器回退（不写死某机器专有字体，避免换机崩版）。
