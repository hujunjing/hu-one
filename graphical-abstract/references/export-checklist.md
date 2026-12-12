# 导出自查清单

交付前逐条核对（`manifest.json` 会记录渲染器与导出检查，但最终判断看实际文件）：

- [ ] `figureNN.svg` 是分层源文件：`layer-title/panels/edges/entities/legend` 层存在，
      文字是 `<text>`（不是转曲路径），每图元带 `data-source`/`data-kind`/`data-panel`。
- [ ] `figureNN.png` 达到 `page.dpi`（默认 300），尺寸 = `width_mm`×`height_mm`。
- [ ] `figureNN.pdf` 矢量导出，`pdftotext` 能抽出中文/符号/单位（文字可选）；
      `pdffonts` 显示字体 `emb=yes`（已嵌入），否则 manifest 会告警。
- [ ] 画布尺寸符合输入约束；实体/面板不越界（`layout_check` 会告警）。
- [ ] 字体：CJK 用 Noto Sans CJK（自动发现），无「□」方框；PDF 文字不丢。
- [ ] 字号：`base_font_pt` ≥ 7（<7 时脚本告警「字号过小」，最小字号约 base×0.68）。
- [ ] 图例与图面一致：边类型一一对应、colorbar 与色阶一致、单位写清。
- [ ] `data-map.json`：每个 glyph 有 `source`，有数值的 glyph 有 `value`+`value_source`，
      `source_index` 反向索引完整。
- [ ] 文件数 ≤50、单文件 ≤500KB、总量 ≤2MB、无 symlink、无任何密钥/token。
