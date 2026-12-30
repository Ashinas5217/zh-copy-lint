# PPTX / HTML 演示稿工程与视觉验收清单

交付 `.pptx` 或单文件 `.html` 演示稿前，逐项核对以下工程细节，避免出现“文案过了但版面翻车”。

---

## 1. 模板与母版（`.pptx`）

1. **复用原版模板，零重画壳子**：企业内部汇报优先直接复制既有正式 `.pptx` 模板，保留原版封面、背景、Logo 与标准色板，不从空白页硬拼假模板。
2. **核查母版与版式（Slide Master / Layout）**：
   - 批量生成内页前，先列出模板里所有 `slide_masters` 与 `slide_layouts`，确认选用的是当前正式母版，避免误用模板中残留的历史旧母版或带旧水印的版式。
   - 删除原模板自带的“汇报说明/填写指引”占位页后再导出。
3. **无未还原占位符**：全稿扫描确保不存在 `XX`、`区域A`、`N1–N8`、`待填`、`待补` 等草稿占位字符。

---

## 2. 中文字体与样式绑定（`python-pptx`）

用 `python-pptx` 写入中文文本时，仅设置 `run.font.name = "微软雅黑"` 在部分办公软件（如 WPS）导出 PDF 时会回退为宋体。必须同时设置东亚字体与复杂脚本字体：

```python
from pptx.oxml.ns import qn

def set_cjk_font(run, font_name="微软雅黑"):
    run.font.name = font_name
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:latin", "a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = rPr.makeelement(qn(tag), {})
            rPr.append(el)
        el.set("typeface", font_name)
```

---

## 3. 排版与视觉红线

1. **单个文字块 ≤ 30 字**：超过时优先拆成「大数字 + 短标签」「2×2 卡片」「胶囊标签」或「单行动作条」。
2. **卡片内容严格归位**：每张卡片只讲该卡片标题对应的指标或动作，不把其他指标的补充解释塞进去。
3. **高对比度与零遮挡**：
   - 浅底页与深底封面/封底切换时，逐页核对字色对比度（严禁白底白字、深底黑字）。
   - 图表坐标轴、数据标签、线条不得压字；内容一屏完整展示，不得超页或压住底部页码/导航栏。
4. **图表与图标克制**：
   - 分类变量（如月度档位）用色块/矩阵而非折线，避免暗示连续变化。
   - HTML 演示稿如需图标，优先使用统一风格的内联 SVG，不混用多套杂乱 Emoji。

---

## 4. 导出与逐页视觉验收

1. **导出高清晰度 PDF / 逐页 PNG**（Windows WPS / LibreOffice / Playwright）：
   - WPS CLI 示例：`kwpsconvert.exe ppt2pdf <src.pptx> -o <out.pdf> --image-quality high`
   - LibreOffice 示例：`soffice --headless --convert-to pdf <src.pptx>`
2. **逐页目视检查 5 项**：
   - [ ] 零文字溢出文本框、零截断
   - [ ] 零单字孤行（尤其是表格末列尾字折行）
   - [ ] 零元素重叠、零线条压字
   - [ ] 零中文字体回退（宋体/方框乱码）
   - [ ] 零残留旧模板页眉、水印或未删除的占位框
3. **交付前跑一次文案自动巡检**：
   ```bash
   python scripts/lint_ppt_copy.py <src.pptx 或 deck.html> --strict
   ```
