---
name: ppt-wording-guard
description: >-
  Enforce concise, objective, anti-AI-jargon Chinese wording and layout rules
  for executive/operational PPTs, annual reviews, business retrospectives, and
  HTML slide decks (especially retail / chain-store operations). Use when
  drafting, rewriting, reviewing, or auditing slide titles, body cards, data
  tables, speaker notes, or .pptx/.html/.md deck copy.
---

# PPT 措辞与去 AI 味守卫（ppt-wording-guard）

用于在起草、改写、审校述职报告、经营复盘、质量/食安复盘和 HTML 演示稿时，统一采用**克制、客观、无 AI 腔的真实书面业务短语**。

## 适用场景
- 撰写或润色年终述职、月度/季度经营复盘、专题复盘 PPT（`.pptx` / `.html` / `.md`）
- 把汇报人的口头素材改写成可上页面的书面短语和讲稿备注
- 交付前对整套演示稿执行禁用词、口径杂质、字数和排版自检

## 执行流程（4 步）

### 1. 先核底稿再动笔
- 涉及业务数据时，先核对最新原始数据与实际完成时间，不凭记忆补数，不把单月切片充当年度结果，不拿次月排期冒充已完成项。
- 区分**客观原因**（如人员不足）与**考核扣分项**（如抽检、操作规范失分），绝不混写在同一条因果里。
- 区分**区域自用工具**与**跨区/部门共享输出**，只写业务动作，不写底层技术步骤和内部脚本名称。

### 2. 按红线撰写 / 改写
按需查阅参考文档（渐进加载，不必全篇背诵）：
- 完整 7 大模块红线与替换表：[references/redlines-full.md](./references/redlines-full.md)
- 正反改写对照库（AI 腔 / 口语 / 怪词 / 端水补丁 / 扣帽子）：[references/rewrite-examples.md](./references/rewrite-examples.md)
- `.pptx` 模板母版、字体与转 PDF 视觉验收清单：[references/pptx-engineering-checklist.md](./references/pptx-engineering-checklist.md)

**必守 6 条底线：**
1. **结构**：单行标题直给现状或结果，不把致命短板写进主标题，不用空泛包装词；内容格式为「标签 + 事实 / 动作 / 结果」。
2. **去 AI 腔**：删掉空壳词、夸张词、四字硬拼词、AI 防杠端水补丁，不替一线扣主观帽子，不把口语原文搬上页面。
3. **干净呈现**：已达标指标只写“达成”，判定列只放单一状态标签；百分数变动统一写 `%`（不用 `pp` / `个百分点`）；页面、副标题、图注、页脚零注释、零核数尾巴、零分类小标签。
4. **讲稿同步书面化**：演讲备注同样改写成克制的书面表达，不照搬口述。
5. **质量/食安复盘**：保留「人、机、料、法、环」标准结构，清爽短句呈现，优先附真实整改现场图。
6. **字数与密度**：单个文字块不超过 **30 字**，拒绝大段文字墙，拆成大数字、胶囊标签、矩阵格或单行动作条。

### 3. 运行自动巡检脚本
交付前对 `.md` / `.txt` / `.html` / `.pptx` 执行零依赖巡检脚本 [scripts/lint_ppt_copy.py](./scripts/lint_ppt_copy.py)（规则存放在 [rules/](./rules/)，默认加载通用包 `core`，连锁零售/门店运营场景叠加 `retail-ops`）：

```bash
# 通用汇报检查（默认 core 包）
python scripts/lint_ppt_copy.py <文件路径>
# 连锁零售 / 门店运营检查（叠加行业包 + 严格模式）
python scripts/lint_ppt_copy.py <文件路径> --pack core,retail-ops --strict
# 使用白名单豁免特定术语或上下文
python scripts/lint_ppt_copy.py <文件路径> --allowlist examples/allowlist.example.json
# 输出 JSON 便于程序化汇总
python scripts/lint_ppt_copy.py <文件路径> --pack all --format json
```

### 4. 逐项清理与视觉验收
- 修复脚本报出的所有 `[ERROR]`（禁用词、注释尾巴、防杠补丁、生造词、技术泄露、口语词、单位错误）。
- 复查所有 `[WARN]`（超过 30 字的文字块），拆分精简或转移至图形/表格。
- 若交付 `.pptx` 或 `.html`，按 [references/pptx-engineering-checklist.md](./references/pptx-engineering-checklist.md) 导出 PDF/截图逐页核验零越界、零遮挡、零字体回退、零旧母版水印。
