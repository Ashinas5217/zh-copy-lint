# ppt-wording-guard

[English](./README.md) | **简体中文**

一套面向**述职报告、经营复盘、专题复盘 PPT / HTML 演示稿**的**去 AI 味措辞规范 + 零依赖 Python 自动巡检 CLI**，同时采用标准 Agent Skill 结构，可直接接入 Claude Code、Codex、Antigravity、Cursor、Orca 或 CI 流程。

## 解决什么问题

AI 起草中文汇报材料时，最常见 6 类“一眼假”问题：

1. **满屏 AI 壳词与夸张词**：`赋能`、`抓手`、`闭环`、`拉通`、`颗粒度`、`稳步向好`、`全面占优`、`王牌`、`硬仗`。
2. **替一线扣帽子或加防杠补丁**：`扫码走形式`、`流于形式`、`（仍以人工核对为准）`、`客观因素不作为推责理由`。
3. **生造非业务怪词**：`备货占台无区隔`、`巡查偏粗`、`无回流`、`触发红码`、`巩固计划`。
4. **把口语原文直接搬上页面**：`非常缺人`、`顶得住`、`边干边带`、`拉群接龙`、`跟到底`。
5. **把核数过程和技术细节泄露到台面**：`（来源：…）`、`口径说明`、`待核对`、`月度算术平均`、`机位初筛`、`识别提速`。
6. **Word 式文字墙**：单个卡片塞进 60 字以上段落，难以一眼扫完。

本项目将规则外置拆分为**通用包**与**行业包**，配套**白名单机制**与零依赖巡检脚本，既可给 AI Agent 做写作约束，也可直接做交付前自动闸门。

## 仓库结构

```text
ppt-wording-guard/
├── SKILL.md                              # 标准 Agent Skill 入口（frontmatter + 4 步工作流）
├── README.md                             # 英文说明
├── README.zh-CN.md                       # 中文说明（本文件）
├── LICENSE                               # MIT License
├── rules/
│   ├── core.json                         # 通用规则包（默认加载，适合各行业汇报）
│   └── retail-ops.json                   # 连锁零售 / 门店运营行业包（按需启用）
├── examples/
│   └── allowlist.example.json            # 白名单配置示例
├── references/
│   ├── redlines-full.md                  # 完整 7 大模块红线清单与替换表
│   ├── rewrite-examples.md               # 正反改写对照库
│   └── pptx-engineering-checklist.md     # PPTX 母版、中文字体绑定与 PDF 视觉验收清单
├── scripts/
│   └── lint_ppt_copy.py                  # 零依赖 Python 3 自动巡检脚本（.md/.txt/.html/.pptx）
└── tests/
    └── test_lint_ppt_copy.py             # 标准库 unittest 回归单测
```

## 快速上手

### 1. 作为独立 CLI 使用（Python 3.9+，零第三方依赖）

支持扫描 **Markdown (`.md`)、纯文本 (`.txt`)、单文件 HTML 演示稿（`.html`，含 `<aside class="notes">` 备注）、PowerPoint（`.pptx`，含正文与演讲者备注）**：

```bash
# 默认仅加载通用包（core），避免跨行业误报
python scripts/lint_ppt_copy.py path/to/deck.pptx

# 叠加行业包（连锁零售 / 门店运营），严格模式命中 ERROR 即返回退出码 1
python scripts/lint_ppt_copy.py path/to/deck.pptx --pack core,retail-ops --strict

# 查看所有内置规则包
python scripts/lint_ppt_copy.py --list-packs

# 自定义字数阈值（默认 30 字）并输出 JSON
python scripts/lint_ppt_copy.py path/to/outline.md --max-chars 30 --format json
```

运行测试：

```bash
python -m unittest discover -s tests -v
```

### 2. 规则外置与分包（通用包 / 行业包 / 自定义包）

所有规则存放在 `rules/*.json`，改词表或扩充行业规则无需改动 Python 代码：

| 规则包 | 适用范围 | 调用方式 |
| --- | --- | --- |
| `core`（默认） | 各行业通用：去 AI 壳词、夸张词、标题包装词、口语词、防杠补丁、核数尾巴、`%` 单位规范 | `--pack core` |
| `retail-ops` | 连锁零售 / 门店运营：门店常用替换词、食安与巡店表达、防技术步骤与生硬简称泄露 | `--pack core,retail-ops` |
| `all` | 加载 `rules/` 下全部内置规则包 | `--pack all` |
| 自定义 JSON | 任意符合 `rules/*.json` 结构的团队自定义规则文件 | `--pack core,./my-rules.json` |

### 3. 白名单与行内豁免机制

支持 3 种粒度的精准放行，避免误杀合法专业词：

1. **命令行临时放行**：
   ```bash
   python scripts/lint_ppt_copy.py deck.pptx --allow 聚焦,迭代 --ignore-category block_length
   ```
2. **白名单 JSON 文件**（示例见 [examples/allowlist.example.json](./examples/allowlist.example.json)）：
   通过 `--allowlist allowlist.json` 指定，或在当前目录放置 `.ppt-wording-allowlist.json` 自动加载（传 `--no-allowlist` 可跳过）：
   ```json
   {
     "terms": ["聚焦"],
     "patterns": ["产品迭代计划"],
     "categories": []
   }
   ```
   - `terms`：按精确命中词放行。
   - `patterns`：按上下文正则放行（只豁免落在合法短语内的匹配，不全局关闭该词）。
   - `categories`：忽略整类规则（如 `block_length`）。
3. **行内忽略标记**：在 Markdown / HTML 中加入 `<!-- ppt-guard: ignore -->`，或在纯文本 / PPTX 段落中加入 `[ppt-guard: ignore]`，即可跳过该文字块检查。

### 4. 作为 Agent Skill 安装

```bash
git clone https://github.com/Ashinas5217/ppt-wording-guard.git ~/.agents/skills/ppt-wording-guard
```

| 工具 / 平台 | 推荐放置路径 |
| --- | --- |
| **Claude Code** | `~/.claude/skills/ppt-wording-guard/` 或 `<项目>/.claude/skills/ppt-wording-guard/` |
| **Antigravity / 通用 `.agents`** | `~/.agents/skills/ppt-wording-guard/` 或 `<项目>/.agents/skills/ppt-wording-guard/` |
| **Orca** | `<bot-home>/skills/ppt-wording-guard/` |
| **Codex / Cursor** | 直接引用本仓库 `SKILL.md` 与 `references/` |

## 核心规范速览

- **总原则**：正文和讲稿备注统一用克制的书面短语（`标签 + 事实 / 动作 / 结果`），不照搬口语、不加防杠端水补丁、不替一线扣帽子。
- **标题**：单行直给现状或结果，不把致命短板写进主标题，不用空泛包装词。
- **数据**：已达标指标只写“达成”；百分数变动统一写 `%`（不用 `pp` / `个百分点`）；页面与页脚零来源注释、零核数尾巴；客观原因与考核扣分项分开写。
- **排版与边界**：单个文字块 ≤ 30 字，用大数字、矩阵格或单行动作条替代段落墙；只写业务动作，不写技术前置步骤；质量/食安复盘保留「人、机、料、法、环」框架。

完整规则见 [references/redlines-full.md](./references/redlines-full.md)，改写对照见 [references/rewrite-examples.md](./references/rewrite-examples.md)。

## License

MIT — 详见 [LICENSE](./LICENSE)。
