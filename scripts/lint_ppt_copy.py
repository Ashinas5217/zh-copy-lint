#!/usr/bin/env python3
"""Zero-dependency linter for Chinese executive/operational PPT copy.

Supports .md, .txt, .html, and .pptx (both slides and speaker notes).
Checks banned AI jargon, colloquialisms, hedging patches, subjective labels,
invented non-operational terms, title wrappers, footnote/source leaks,
percentage unit style, technical leaks, and per-block character limits.
"""

from __future__ import annotations

import argparse
import html as html_mod
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple


@dataclass(frozen=True)
class TextBlock:
    location: str
    text: str
    is_note: bool = False


@dataclass(frozen=True)
class Finding:
    file: str
    location: str
    severity: str  # "error" or "warn"
    category: str
    matched: str
    suggestion: str
    snippet: str


@dataclass(frozen=True)
class Rule:
    category: str
    pattern: re.Pattern[str]
    suggestion: str
    severity: str = "error"


def _literal_rules(
    category: str,
    terms: Sequence[Tuple[str, str]],
    severity: str = "error",
) -> List[Rule]:
    ordered = sorted(terms, key=lambda item: len(item[0]), reverse=True)
    return [
        Rule(
            category=category,
            pattern=re.compile(re.escape(term)),
            suggestion=suggestion,
            severity=severity,
        )
        for term, suggestion in ordered
    ]


def build_rules() -> List[Rule]:
    rules: List[Rule] = []

    ai_jargon_terms = [
        "前移到异常发生之前",
        "跨区域复制",
        "机制可复用",
        "复盘验收",
        "前置拦截",
        "释放时间",
        "颗粒度",
        "评价池",
        "赋能",
        "抓手",
        "闭环",
        "拉通",
        "对齐",
        "聚焦",
        "迭代",
        "底座",
        "防线",
        "造血",
        "锁定",
        "蓄水",
    ]
    rules.extend(
        _literal_rules(
            "ai_jargon",
            [(t, "删除空壳词，直接写具体动作") for t in ai_jargon_terms],
        )
    )
    rules.append(
        Rule(
            category="ai_jargon",
            pattern=re.compile(r"从[“\"「][^”\"」]{1,12}[”\"」]转为[“\"「][^”\"」]{1,12}[”\"」]"),
            suggestion="删去“从XX转为XX”套话结构，直接写现行动作与结果",
        )
    )

    exaggeration_terms = [
        "具备冲前基础",
        "具备冲前能力",
        "稳步向好",
        "稳步拉升",
        "持续拉升",
        "全面达标",
        "全年满分",
        "全面占优",
        "正面交锋",
        "王牌",
        "硬仗",
    ]
    rules.extend(
        _literal_rules(
            "exaggeration",
            [(t, "删除夸张定性词，直接写客观数字") for t in exaggeration_terms],
        )
    )

    replace_terms = [
        ("管理人才输出", "改用“店长培养 / 经理培养”"),
        ("人才复制", "改用“店长培养 / 经理培养”"),
        ("稳住人员梯队", "改用“保障人员梯队”"),
        ("根因分析", "改用“原因排查”"),
        ("加密巡店", "改用“增加巡店频次”"),
        ("接区首年", "改用具体时间段（如“本年 Q1 接手后”）"),
        ("连续新增", "改用具体时间与数量"),
        ("输送至", "改用“任”"),
        ("归因", "改用“原因”"),
        ("根因", "改用“原因”"),
        ("纠偏", "改用“整改”"),
        ("落地", "改用“执行”"),
        ("压降", "改用“降低”"),
        ("位列", "改用“排名”"),
        ("督导", "改用“经理”"),
        ("存量", "改用具体门店对象（如“老店”）"),
    ]
    rules.extend(_literal_rules("replace_term", replace_terms))
    rules.append(
        Rule(
            category="replace_term",
            pattern=re.compile(r"受[^，。；、\s]{1,10}(?:拖累|影响)"),
            suggestion="避免推责语气，改用“出现失分 / XX 失分”",
        )
    )
    rules.append(
        Rule(
            category="replace_term",
            pattern=re.compile(r"修复[^，。；、\s]{0,6}评分|评分修复"),
            suggestion="评分相关改用“提升”",
        )
    )

    title_wrappers = [
        "年度经营结论",
        "现状与延续",
        "执行摘要",
        "扩张质量",
        "排名节奏",
    ]
    rules.extend(
        _literal_rules(
            "title_wrapper",
            [(t, "删除标题空泛包装词，直接写现状或核心结果") for t in title_wrappers],
        )
    )

    colloquial_terms = [
        "非常缺人",
        "边干边带",
        "恩威并施",
        "拉群接龙",
        "顶得住",
        "跟到底",
        "得劲儿",
        "搞一下",
        "卡严",
    ]
    rules.extend(
        _literal_rules(
            "colloquial",
            [(t, "口语表达改写成克制书面短语") for t in colloquial_terms],
        )
    )

    hedging_and_invented = [
        ("客观因素不作为推责理由", "删除 AI 防杠端水句，客观原因与扣分项分开直陈"),
        ("仍以人工核对为准", "删除 AI 防杠端水补丁"),
        ("不作为推责理由", "删除 AI 防杠端水句"),
        ("不依赖单屏机弹窗", "删除 AI 防杠补丁句"),
        ("备货占台无区隔", "改用门店真实表达，如“未开封常温物料放置操作台面”"),
        ("到店必查问责", "改用真实管理动作，如“经理到店检查并对异常项通报”"),
        ("扫码走形式", "不替一线扣主观帽子，直接写“班次漏扫码”等客观事实"),
        ("责任心不足", "不替一线扣主观帽子，直接陈述未执行的具体事实"),
        ("流于形式", "不替一线扣主观帽子，直接陈述未执行的具体事实"),
        ("防止回流", "改用“整改后持续复查，未再出现同类问题”"),
        ("巡查偏粗", "改用“巡店检查不到位”"),
        ("触发红码", "改用“扫出红码”"),
        ("经过还原", "改用“事件经过”或直接列事实"),
        ("巩固计划", "直接写“整改与复查安排”"),
        ("无回流", "改用“未再复发 / 复查正常”"),
    ]
    rules.extend(_literal_rules("ai_hedging_or_invented", hedging_and_invented))

    footnote_leaks = [
        "月度算术平均",
        "口径说明",
        "数据来源",
        "数据口径",
        "公开采集",
        "不含某日",
        "过程监测",
        "待核对",
        "待补值",
        "待填",
        "留空",
    ]
    rules.extend(
        _literal_rules(
            "footnote_leak",
            [(t, "核数过程与来源注释不带上页面，移出正文与页脚") for t in footnote_leaks],
        )
    )
    rules.append(
        Rule(
            category="footnote_leak",
            pattern=re.compile(r"[（(]\s*来源\s*[:：]"),
            suggestion="删除页面/图注里的“（来源：…）”注释",
        )
    )
    rules.append(
        Rule(
            category="footnote_leak",
            pattern=re.compile(r"[（(]\s*总监\s*[:：]"),
            suggestion="归属组织只写部门和区域，删去多余“（总监：…）”括号",
        )
    )
    rules.append(
        Rule(
            category="footnote_leak",
            pattern=re.compile(r"按[^，。；\n]{1,12}口径排除"),
            suggestion="删除“按 XX 口径排除……”式自我解释句",
        )
    )

    rules.extend(
        _literal_rules(
            "unit_style",
            [("个百分点", "百分数变动统一写“%”，不写“个百分点”")],
        )
    )
    rules.append(
        Rule(
            category="unit_style",
            pattern=re.compile(r"(?<![A-Za-z])pp(?![A-Za-z])", re.IGNORECASE),
            suggestion="百分数变动统一写“%”，不使用“pp”",
        )
    )

    tech_and_abbrev = [
        ("回放监控", "只写业务排查与管理动作，不写技术前置步骤"),
        ("机位初筛", "只写业务排查内容，不写技术前置步骤"),
        ("监控回看", "只写业务排查内容，不写技术前置步骤"),
        ("识别提速", "不写底层技术优化词，聚焦业务频次与结果"),
        ("遮挡识别", "不写底层视觉技术词"),
        ("代填小程序", "内部脚本动作不放台面"),
        ("文档归档", "内部辅助脚本不放台面"),
        ("着装与播报", "改用完整业务表达"),
    ]
    rules.extend(_literal_rules("tech_or_abbrev", tech_and_abbrev))
    rules.append(
        Rule(
            category="tech_or_abbrev",
            pattern=re.compile(r"\d+\s*店全覆"),
            suggestion="改用完整表达“覆盖全区全部门店”或“覆盖全区 N 家门店”",
        )
    )
    rules.append(
        Rule(
            category="tech_or_abbrev",
            pattern=re.compile(r"(?:早班|晚班)\s*\d+\s*项"),
            suggestion="写明具体检查内容，不用生硬简称",
        )
    )

    return rules


def _strip_md_syntax(line: str) -> str:
    text = line.strip()
    text = re.sub(r"^#{1,6}\s+", "", text)
    text = re.sub(r"^[-*+]\s+", "", text)
    text = re.sub(r"^\d+\.\s+", "", text)
    text = re.sub(r"^>\s*", "", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"__([^_]+)__", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return text.strip()


def extract_markdown_blocks(path: Path) -> List[TextBlock]:
    blocks: List[TextBlock] = []
    in_code_fence = False
    in_frontmatter = False
    lines = path.read_text(encoding="utf-8").splitlines()

    for idx, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if idx == 1 and stripped == "---":
            in_frontmatter = True
            continue
        if in_frontmatter:
            if stripped == "---":
                in_frontmatter = False
            continue
        if stripped.startswith("```"):
            in_code_fence = not in_code_fence
            continue
        if in_code_fence or not stripped:
            continue
        if re.fullmatch(r"\|?[\s:\-|]+\|?", stripped) and "-" in stripped:
            continue
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            for col_idx, cell in enumerate(cells, start=1):
                clean = _strip_md_syntax(cell)
                if clean:
                    blocks.append(TextBlock(location=f"L{idx}:C{col_idx}", text=clean))
            continue
        clean = _strip_md_syntax(stripped)
        if clean:
            blocks.append(TextBlock(location=f"L{idx}", text=clean))
    return blocks


def _clean_html_text(fragment: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", fragment)
    return re.sub(r"\s+", " ", html_mod.unescape(txt)).strip()


def extract_html_blocks(path: Path) -> List[TextBlock]:
    raw = path.read_text(encoding="utf-8")
    # Remove HTML comments, <style>, <script>, <title>, and <noscript> blocks.
    cleaned = re.sub(r"<!--[\s\S]*?-->", " ", raw)
    cleaned = re.sub(
        r"<(?:style|script|title|noscript)\b[^>]*>[\s\S]*?</(?:style|script|title|noscript)>",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )

    sections = re.split(r"(?=<section\b)", cleaned, flags=re.IGNORECASE)
    slide_chunks: List[Tuple[str, str]] = []
    if len(sections) > 1:
        for i, sec in enumerate(sections[1:], start=1):
            slide_chunks.append((f"Slide {i}", sec))
    else:
        slide_chunks.append(("HTML", cleaned))

    notes_re = re.compile(
        r"<aside\b[^>]*\bclass\s*=\s*['\"][^'\"]*\bnotes?\b[^'\"]*['\"][^>]*>([\s\S]*?)</aside>",
        re.IGNORECASE,
    )
    block_tags = re.compile(
        r"</?(?:h[1-6]|p|li|td|th|div|section|article|aside|header|footer|br|tr)\b[^>]*>",
        re.IGNORECASE,
    )
    blocks: List[TextBlock] = []
    for prefix, chunk in slide_chunks:
        note_idx = 0

        def _collect_note(match: re.Match[str]) -> str:
            nonlocal note_idx
            note_text = _clean_html_text(match.group(1))
            if note_text:
                note_idx += 1
                blocks.append(
                    TextBlock(location=f"{prefix} Note #{note_idx}", text=note_text, is_note=True)
                )
            return " "

        body_chunk = notes_re.sub(_collect_note, chunk)
        part_idx = 0
        for part in block_tags.split(body_chunk):
            txt = _clean_html_text(part)
            if txt:
                part_idx += 1
                blocks.append(TextBlock(location=f"{prefix} #{part_idx}", text=txt, is_note=False))
    return blocks


def _slide_sort_key(name: str) -> int:
    digits = "".join(ch for ch in Path(name).stem if ch.isdigit())
    return int(digits) if digits else 0


def _extract_pptx_xml_paragraphs(xml_bytes: bytes) -> List[str]:
    root = ET.fromstring(xml_bytes)
    paragraphs: List[str] = []
    for p_el in root.iter():
        if p_el.tag.endswith("}p"):
            runs = [t.text for t in p_el.iter() if t.tag.endswith("}t") and t.text]
            joined = "".join(runs).strip()
            if joined:
                paragraphs.append(joined)
    return paragraphs


def extract_pptx_blocks(path: Path) -> List[TextBlock]:
    blocks: List[TextBlock] = []
    with zipfile.ZipFile(path, "r") as zf:
        slide_names = sorted(
            [
                n
                for n in zf.namelist()
                if n.startswith("ppt/slides/slide") and n.endswith(".xml")
            ],
            key=_slide_sort_key,
        )
        for s_name in slide_names:
            slide_no = _slide_sort_key(s_name)
            for idx, para in enumerate(_extract_pptx_xml_paragraphs(zf.read(s_name)), start=1):
                blocks.append(TextBlock(location=f"Slide {slide_no} P{idx}", text=para, is_note=False))

        note_names = sorted(
            [
                n
                for n in zf.namelist()
                if n.startswith("ppt/notesSlides/notesSlide") and n.endswith(".xml")
            ],
            key=_slide_sort_key,
        )
        for n_name in note_names:
            note_no = _slide_sort_key(n_name)
            for idx, para in enumerate(_extract_pptx_xml_paragraphs(zf.read(n_name)), start=1):
                if para.isdigit() and len(para) <= 3:
                    continue
                blocks.append(TextBlock(location=f"Note {note_no} P{idx}", text=para, is_note=True))
    return blocks


def extract_blocks(path: Path) -> List[TextBlock]:
    suffix = path.suffix.lower()
    if suffix in {".md", ".markdown", ".txt"}:
        return extract_markdown_blocks(path)
    if suffix in {".html", ".htm"}:
        return extract_html_blocks(path)
    if suffix == ".pptx":
        return extract_pptx_blocks(path)
    raise ValueError(f"Unsupported file type: {path.suffix} (supported: .md, .txt, .html, .pptx)")


def _make_snippet(text: str, start: int, end: int, radius: int = 16) -> str:
    left = max(0, start - radius)
    right = min(len(text), end + radius)
    prefix = "…" if left > 0 else ""
    suffix = "…" if right < len(text) else ""
    return f"{prefix}{text[left:right]}{suffix}"


def _visible_char_count(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def lint_blocks(
    file_label: str,
    blocks: Sequence[TextBlock],
    rules: Sequence[Rule],
    max_chars: int = 30,
    check_length: bool = True,
) -> List[Finding]:
    findings: List[Finding] = []
    for block in blocks:
        # Collect all candidate matches first, then deduplicate longest-span-first across categories.
        candidates: List[Tuple[int, int, Rule, str]] = []
        for rule in rules:
            for match in rule.pattern.finditer(block.text):
                start, end = match.span()
                candidates.append((start, end, rule, match.group(0)))

        candidates.sort(key=lambda item: (-(item[1] - item[0]), item[0]))
        occupied_spans: List[Tuple[int, int]] = []
        accepted: List[Tuple[int, Finding]] = []
        for start, end, rule, matched_text in candidates:
            if any(s <= start and end <= e for s, e in occupied_spans):
                continue
            occupied_spans.append((start, end))
            accepted.append(
                (
                    start,
                    Finding(
                        file=file_label,
                        location=block.location,
                        severity=rule.severity,
                        category=rule.category,
                        matched=matched_text,
                        suggestion=rule.suggestion,
                        snippet=_make_snippet(block.text, start, end),
                    ),
                )
            )
        accepted.sort(key=lambda item: item[0])
        findings.extend(f for _, f in accepted)

        if check_length and not block.is_note and max_chars > 0:
            length = _visible_char_count(block.text)
            if length > max_chars:
                findings.append(
                    Finding(
                        file=file_label,
                        location=block.location,
                        severity="warn",
                        category="block_length",
                        matched=f"{length} 字",
                        suggestion=f"单个文字块建议不超过 {max_chars} 字，拆成标签、大数字或单行动作条",
                        snippet=block.text[:48] + ("…" if len(block.text) > 48 else ""),
                    )
                )
    return findings


def collect_target_files(paths: Iterable[str]) -> List[Path]:
    supported = {".md", ".markdown", ".txt", ".html", ".htm", ".pptx"}
    targets: List[Path] = []
    for raw in paths:
        p = Path(raw)
        if not p.exists():
            raise FileNotFoundError(f"Path not found: {p}")
        if p.is_file():
            targets.append(p)
        else:
            for child in sorted(p.rglob("*")):
                if child.is_file() and child.suffix.lower() in supported:
                    targets.append(child)
    return targets


def format_text_report(findings: Sequence[Finding]) -> str:
    if not findings:
        return "PASS: 未发现措辞红线命中或超长文字块。"

    errors = sum(1 for f in findings if f.severity == "error")
    warns = sum(1 for f in findings if f.severity == "warn")
    lines = [f"共检出 {len(findings)} 项（ERROR: {errors}，WARN: {warns}）"]
    for f in findings:
        tag = f.severity.upper()
        lines.append(
            f"[{tag}] {f.file} ({f.location}) <{f.category}> 命中「{f.matched}」 -> {f.suggestion}"
        )
        lines.append(f"        上下文: {f.snippet}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        description="检查 PPT 文案（.md/.txt/.html/.pptx）是否违反去 AI 味与排版红线"
    )
    parser.add_argument("paths", nargs="+", help="待检查的文件或目录路径")
    parser.add_argument(
        "--max-chars",
        type=int,
        default=30,
        help="单个页面文字块字数上限（默认 30，设 0 关闭）",
    )
    parser.add_argument(
        "--no-length-check",
        action="store_true",
        help="跳过单块字数超限警告，仅检查红线词",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="输出格式：text 或 json",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="严格模式：存在任意 ERROR 即返回退出码 1",
    )
    args = parser.parse_args(argv)

    rules = build_rules()
    all_findings: List[Finding] = []
    try:
        targets = collect_target_files(args.paths)
        for target in targets:
            blocks = extract_blocks(target)
            all_findings.extend(
                lint_blocks(
                    file_label=str(target),
                    blocks=blocks,
                    rules=rules,
                    max_chars=args.max_chars,
                    check_length=not args.no_length_check,
                )
            )
    except (FileNotFoundError, ValueError, zipfile.BadZipFile, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        payload = {
            "summary": {
                "total": len(all_findings),
                "errors": sum(1 for f in all_findings if f.severity == "error"),
                "warnings": sum(1 for f in all_findings if f.severity == "warn"),
            },
            "findings": [asdict(f) for f in all_findings],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(format_text_report(all_findings))

    has_errors = any(f.severity == "error" for f in all_findings)
    return 1 if (args.strict and has_errors) else 0


if __name__ == "__main__":
    raise SystemExit(main())
