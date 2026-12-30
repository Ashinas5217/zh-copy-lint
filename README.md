# ppt-wording-guard

一套面向**述职报告、经营复盘、专题复盘 PPT / HTML 演示稿**的**去 AI 味措辞规范 + 自动化巡检工具**，同时采用标准 Agent Skill 目录结构，可直接接入 Claude Code、Codex、Antigravity、Cursor、OpenCode 等主流 AI 工具，或作为独立 Python CLI 接入 Git / CI 校验。

## 解决什么问题

AI 帮写汇报材料时最容易出现 6 类“一眼假”问题：
1. **满屏 AI 壳词与夸张词**：`赋能`、`抓手`、`闭环`、`拉通`、`颗粒度`、`稳步向好`、`全面占优`、`王牌`、`硬仗`。
2. **替一线扣帽子或加防杠补丁**：`扫码走形式`、`（仍以人工核对为准）`、`客观因素不作为推责理由`。
3. **生造非业务怪词**：`备货占台无区隔`、`巡查偏粗`、`无回流`、`触发红码`、`巩固计划`。
4. **把口语原文直接搬上页面**：`非常缺人`、`顶得住`、`边干边带`、`拉群接龙`、`跟到底`。
5. **把核数过程和技术细节泄露到台面**：`（来源：…）`、`口径说明`、`待核对`、`月度算术平均`、`机位初筛`、`识别提速`。
6. **Word 式文字墙**：一个卡片塞 60 字以上段落，评委扫不完。

本项目把经过多轮真实述职与复盘打磨出的**措辞红线、替换词表、正反改写库、PPT 工程验收清单**打包成一个标准仓库，并附带零依赖 Python 自动巡检脚本。

## 仓库结构

```text
ppt-wording-guard/
├── SKILL.md                               # 标准 Agent Skill 入口（YAML frontmatter + 4 步工作流）
├── README.md                              # 项目说明与安装用法
├── LICENSE                                # MIT License
├── references/
│   ├── redlines-full.md                   # 完整 7 大模块红线清单与禁用替换表
│   ├── rewrite-examples.md                # 正反改写对照库（AI 腔/口语/怪词 → 书面人话）
│   └── pptx-engineering-checklist.md      # PPTX 模板母版、字体绑定与 PDF 视觉验收清单
├── scripts/
│   └── lint_ppt_copy.py                   # 零依赖 Python 3 自动巡检脚本（支持 .md/.txt/.html/.pptx）
└── tests/
    └── test_lint_ppt_copy.py              # 标准 unittest 回归单测
```

## 快速上手

### 1. 作为独立 CLI 巡检工具使用（Python 3.9+，零第三方依赖）

支持直接扫描 **Markdown (`.md`)、纯文本 (`.txt`)、单文件网页演示稿 (`.html`)、PowerPoint (`.pptx`，含正文与演讲者备注)**：

```bash
# 基础巡检
python scripts/lint_ppt_copy.py path/to/deck.pptx

# 严格模式（命中红线即返回非零退出码，可接 pre-commit / CI）
python scripts/lint_ppt_copy.py path/to/deck.html --strict

# 自定义单块字数阈值（默认 30 字）或输出 JSON
python scripts/lint_ppt_copy.py path/to/outline.md --max-chars 30 --format json
```

运行自带单测：

```bash
python -m unittest discover -s tests -v
```

### 2. 作为 Agent Skill 安装

将整个仓库目录复制到对应工具的 `skills/ppt-wording-guard/` 目录下即可自动发现：

| 工具 / 平台 | 推荐放置路径 |
|---|---|
| **Claude Code** | `~/.claude/skills/ppt-wording-guard/` 或 `<项目>/.claude/skills/ppt-wording-guard/` |
| **Antigravity / 通用 `.agents`** | `<项目>/.agents/skills/ppt-wording-guard/` 或 `~/.agents/skills/ppt-wording-guard/` |
| **Orca Bot** | `<bot-home>/skills/ppt-wording-guard/` |
| **Codex / Cursor** | 直接引用本仓库 `SKILL.md` 与 `references/`，或在规则文件中挂载 |

示例（克隆到全局 skills 目录）：

```bash
git clone https://github.com/Ashinas5217/ppt-wording-guard.git ~/.agents/skills/ppt-wording-guard
```

## 核心规范速览

- **总原则**：页面和讲稿备注统一用克制的书面短语（`标签 + 事实 / 动作 / 结果`），不照搬口语、不加端水补丁、不替一线扣帽子。
- **标题**：单行直给现状或结果，不把致命短板写进主标题，不用空泛包装词。
- **数据**：已达标指标只写“达成”；百分数变动统一写 `%`（不用 `pp` / `个百分点`）；页面与页脚零来源注释、零核数尾巴；客观原因与考核扣分项分开写。
- **业务边界**：区域自用与部门共享分开；只写业务动作，不写技术前置步骤和内部脚本；不用生硬简称。
- **排版密度**：单个文字块 ≤ 30 字，用图形、矩阵、大数字、单行动作条替代段落墙；质量/食安复盘保留「人、机、料、法、环」标准框架。

详细规则见 [references/redlines-full.md](./references/redlines-full.md)，改写示例见 [references/rewrite-examples.md](./references/rewrite-examples.md)。

## 隐私与脱敏说明

本仓库已做全量脱敏，不包含任何公司/品牌名称、个人姓名、真实门店信息、业务明细数据或本机路径，可直接公开托管至 GitHub / GitLab。

## License

MIT
