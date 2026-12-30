# ppt-wording-guard

**English** | [简体中文](./README.zh-CN.md)

An Agent Skill and zero-dependency Python CLI linter for keeping Chinese executive and operational slide decks concise, objective, and free of AI-generated jargon.

Built for annual reviews, business retrospectives, quality/food-safety reviews, and single-file HTML or PowerPoint decks (`.pptx`, `.html`, `.md`, `.txt`).

## Why

AI-drafted Chinese business slides tend to share six recurring flaws:

1. **Empty buzzwords and hype**: `赋能`, `抓手`, `闭环`, `拉通`, `颗粒度`, `稳步向好`, `全面占优`, `王牌`, `硬仗`.
2. **Hedging disclaimers and subjective labels**: `（仍以人工核对为准）`, `客观因素不作为推责理由`, `扫码走形式`, `流于形式`.
3. **Invented non-operational phrases**: `备货占台无区隔`, `巡查偏粗`, `无回流`, `触发红码`, `巩固计划`.
4. **Raw spoken phrasing pasted onto slides**: `非常缺人`, `顶得住`, `边干边带`, `拉群接龙`, `跟到底`.
5. **Internal audit trails and technical details leaked onto slides**: `（来源：…）`, `口径说明`, `待核对`, `月度算术平均`, `机位初筛`, `识别提速`.
6. **Walls of text**: slide blocks packed with 60+ characters instead of scannable numbers, tags, or single-line action items.

`ppt-wording-guard` separates **universal rules** from **industry rule packs**, supports a flexible **allowlist**, and runs with Python 3 standard library only.

## Repository Layout

```text
ppt-wording-guard/
├── SKILL.md                              # Agent Skill entry (frontmatter + 4-step workflow)
├── README.md                             # English README
├── README.zh-CN.md                       # Chinese README (简体中文)
├── LICENSE                               # MIT License
├── rules/
│   ├── core.json                         # Universal Chinese executive PPT rule pack (default)
│   └── retail-ops.json                   # Chain-store & retail operations industry pack
├── examples/
│   └── allowlist.example.json            # Sample allowlist configuration
├── references/
│   ├── redlines-full.md                  # Full Chinese wording redlines & replacement table
│   ├── rewrite-examples.md               # Before/after rewrite pairs
│   └── pptx-engineering-checklist.md     # Slide master, CJK font binding, and PDF visual check
├── scripts/
│   └── lint_ppt_copy.py                  # Zero-dependency Python 3 linter (.md/.txt/.html/.pptx)
└── tests/
    └── test_lint_ppt_copy.py             # Standard library unittest suite
```

## Quickstart

### 1. Run the CLI Linter (Python 3.9+, stdlib only)

Inspects Markdown (`.md`), plain text (`.txt`), HTML decks (`.html`, including `<aside class="notes">`), and PowerPoint decks (`.pptx`, slides + speaker notes):

```bash
# Lint with the default universal pack (core)
python scripts/lint_ppt_copy.py path/to/deck.pptx

# Enable an industry pack alongside core (or use --pack all)
python scripts/lint_ppt_copy.py path/to/deck.pptx --pack core,retail-ops --strict

# List built-in packs
python scripts/lint_ppt_copy.py --list-packs

# Output JSON for CI / automation
python scripts/lint_ppt_copy.py path/to/outline.md --max-chars 30 --format json
```

Run tests:

```bash
python -m unittest discover -s tests -v
```

### 2. Rule Packs (Core / Industry / Custom)

Rules are externalized as plain JSON files under `rules/` so teams can mix and match without editing Python code:

| Pack | Scope | Usage |
| --- | --- | --- |
| `core` (default) | Universal Chinese executive PPT rules (AI jargon, hype, titles, hedging, footnotes, `%` vs `pp`) | `--pack core` |
| `retail-ops` | Chain-store / retail operations terms, food-safety phrasing, anti-tech-leak rules | `--pack core,retail-ops` |
| `all` | All built-in JSON packs under `rules/` | `--pack all` |
| Custom JSON | Any team-specific `.json` file following the `rules/*.json` schema | `--pack core,./team-rules.json` |

### 3. Allowlist & Inline Suppression

Three ways to exempt legitimate domain terms without weakening the whole ruleset:

1. **CLI flags**:
   ```bash
   python scripts/lint_ppt_copy.py deck.pptx --allow 聚焦,迭代 --ignore-category block_length
   ```
2. **Allowlist JSON file** (see [examples/allowlist.example.json](./examples/allowlist.example.json)):
   Pass `--allowlist allowlist.json`, or place `.ppt-wording-allowlist.json` in your working directory (auto-loaded unless `--no-allowlist` is set):
   ```json
   {
     "terms": ["聚焦"],
     "patterns": ["产品迭代计划"],
     "categories": []
   }
   ```
   - `terms`: exact term exemptions.
   - `patterns`: context regex exemptions (only suppresses matches inside the allowed phrase).
   - `categories`: skip entire categories (e.g. `block_length`).
3. **Inline marker**: add `<!-- ppt-guard: ignore -->` (Markdown / HTML) or `[ppt-guard: ignore]` (text / PPTX) on a line or block to skip linting for that block.

### 4. Install as an Agent Skill

```bash
git clone https://github.com/Ashinas5217/ppt-wording-guard.git ~/.agents/skills/ppt-wording-guard
```

| Tool / Platform | Skill Directory |
| --- | --- |
| **Claude Code** | `~/.claude/skills/ppt-wording-guard/` or `<repo>/.claude/skills/ppt-wording-guard/` |
| **Antigravity / `.agents`** | `~/.agents/skills/ppt-wording-guard/` or `<repo>/.agents/skills/ppt-wording-guard/` |
| **Orca** | `<bot-home>/skills/ppt-wording-guard/` |
| **Codex / Cursor** | Reference `SKILL.md` and `references/` in your project instructions |

## Core Rules at a Glance

- **Tone**: Use restrained operational phrasing (`Label + Fact / Action / Result`) across slides and speaker notes. Avoid raw speech, hedging disclaimers, and subjective blame.
- **Titles**: Single-line factual status or result. Avoid empty wrappers (`执行摘要`, `现状与延续`, `年度经营结论`) and do not lead with fatal weaknesses in the main title.
- **Metrics**: Write `达成` for met targets; express percentage-point changes as `%` (not `pp` or `个百分点`); keep source footnotes and reconciliation notes off slides; separate objective constraints from audit deductions.
- **Density & Layout**: Keep each slide text block within **30 characters**; use KPI callouts, matrices, or single-line action rows instead of paragraphs. Preserve `人、机、料、法、环` for quality/food-safety reviews.

See [references/redlines-full.md](./references/redlines-full.md) and [references/rewrite-examples.md](./references/rewrite-examples.md) for the complete Chinese reference.

## License

MIT — see [LICENSE](./LICENSE).
