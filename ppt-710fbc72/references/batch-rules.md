# 批量一致性规则（整册统一 + 批量后校验）

**判据**：整册多页统一应用规则（页脚/页码/标题位置/留白/字号层级一致），批量处理后校验
文件完整性与导出结果。

## 1. 统一规则，整册应用

- 页脚、页码、标题盒、正文盒的坐标与字号在**所有** content 类页一致（封面/章节页例外）。
- 批量生成时一次传入全部 slides，由 `make_deck.py` 统一套用同一阶梯与版式；**禁止**
  只修封面和前几页、其余页仍旧模板（这是本题明确点名的失败模式）。
- 字号阶梯、主题色、字体槽全册一致，不逐页手改。

## 2. 批量后校验（三关）

1. **完整性**：`python3 -c "import zipfile; zipfile.ZipFile('deck.pptx').testzip()"` 通过；
   `read_deck.py deck.pptx` 能读出页数与文字。
2. **导出一致**：LibreOffice 转 PDF/PNG 成功；`pdftotext` 抽查文字与 pptx 一致；
   `pdffonts` 记录字体回退；图片页在 PDF 里可见（不丢图）。
3. **逐页核对**：每页标题位置/字号/页脚/页码一致；页数符合 `max_slides`。

## 3. 复跑与版本

- 相同输入 + 相同模板 → `deck.pptx` 与 `evidence-map` **字节一致**（确定性）。
- 每次修改后 `version` +1，`change_record` 追加一条（改了什么、为什么、影响哪些页）。
- 校验不过就停在失败处，把失败页与原因写进 `change_record`，不假装通过。

## 4. 部分结果

- 某页图缺失、字体回退、导出失败等：继续产出其余页，`result.json` 标 `status:"partial"`，
  `uncertainty` 与 `change_record` 写明哪些页受影响，不整册放弃。
