# ppt-wording-guard

An Agent Skill and zero-dependency Python CLI linter for keeping Chinese executive and operational slide decks concise, objective, and free of AI-generated jargon.

Designed for annual reviews, business retrospectives, quality/food-safety reviews, and single-file HTML/PowerPoint decks (`.pptx`, `.html`, `.md`, `.txt`).

## Why

AI-drafted Chinese business slides tend to share six recurring flaws:

1. **Empty buzzwords and hype**: `赋能`, `抓手`, `闭环`, `拉通`, `颗粒度`, `稳步向好`, `全面占优`, `王牌`, `硬仗`.
2. **Hedging disclaimers and subjective labels**: `（仍以人工核对为准）`, `客观因素不作为推责理由`, `扫码走形式`, `流于形式`.
3. **Invented non-operational phrases**: `备货占台无区隔`, `巡查偏粗`, `无回流`, `触发红码`, `巩固计划`.
4. **Raw spoken phrasing pasted onto slides**: `非常缺人`, `顶得住`, `边干边带`, `拉群接龙`, `跟到底`.
5. **Internal audit trails and technical details leaked onto slides**: `（来源：…）`, `口径说明`, `待核对`, `月度算术平均`, `机位初筛`, `识别提速`.
6. **Walls of text**: slide blocks packed with 60+ characters instead of scannable numbers, tags, or single-line action items.

`ppt-wording-guard` packages a strict wording style guide, replacement table, before/after rewrite reference, PPTX layout checklist, and a zero-dependency linter so both AI agents and CI pipelines enforce the same standard.

## Repository Layout

```text
ppt-wording-guard/
├── SKILL.md                              # Standard Agent Skill entry (frontmatter + 4-step workflow)
├── README.md                             # Project overview and usage
├── LICENSE                               # MIT License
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

### 1. Run as a Standalone CLI Linter (Python 3.9+, stdlib only)

Inspects Markdown (`.md`), plain text (`.txt`), HTML slide decks (`.html`, including `<aside class="notes">`), and PowerPoint decks (`.pptx`, both slides and speaker notes):

```bash
# Lint a deck or directory
python scripts/lint_ppt_copy.py path/to/deck.pptx

# Strict mode: exit with code 1 if any error-level rule matches (for pre-commit / CI)
python scripts/lint_ppt_copy.py path/to/deck.html --strict

# Custom per-block character threshold (default: 30) and JSON output
python scripts/lint_ppt_copy.py path/to/outline.md --max-chars 30 --format json
```

Run the test suite:

```bash
python -m unittest discover -s tests -v
```

### 2. Install as an Agent Skill

Clone or copy this repository into your agent's `skills/ppt-wording-guard/` directory:

| Tool / Platform | Skill Directory |
| --- | --- |
| **Claude Code** | `~/.claude/skills/ppt-wording-guard/` or `<repo>/.claude/skills/ppt-wording-guard/` |
| **Antigravity / `.agents`** | `~/.agents/skills/ppt-wording-guard/` or `<repo>/.agents/skills/ppt-wording-guard/` |
| **Orca** | `<bot-home>/skills/ppt-wording-guard/` |
| **Codex / Cursor** | Reference `SKILL.md` and `references/` in your project instructions |

```bash
git clone https://github.com/Ashinas5217/ppt-wording-guard.git ~/.agents/skills/ppt-wording-guard
```

## Core Rules at a Glance

- **Tone**: Use concise, restrained operational phrasing (`Label + Fact / Action / Result`) across both slides and speaker notes. Never paste raw speech, hedging disclaimers, or subjective blame.
- **Titles**: Single-line factual status or outcome. Avoid vague wrappers (`执行摘要`, `现状与延续`, `年度经营结论`) and do not lead with fatal weaknesses in the main title.
- **Metrics**: State `达成` for met targets with no extra commentary; express percentage-point changes uniformly as `%` (never `pp` or `个百分点`); keep source footnotes and reconciliation notes off slides; separate objective constraints from audit deductions.
- **Scope**: Report business actions and results—not internal scripts or technical preprocessing steps.
- **Density & Layout**: Keep each slide text block within **30 characters**; replace paragraphs with KPI callouts, matrices, or single-line action rows. Preserve the standard `人、机、料、法、环` framework for quality/food-safety reviews.

See [references/redlines-full.md](./references/redlines-full.md) for the complete Chinese rulebook and [references/rewrite-examples.md](./references/rewrite-examples.md) for rewrite examples.

## License

MIT — see [LICENSE](./LICENSE).
