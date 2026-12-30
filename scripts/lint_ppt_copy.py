#!/usr/bin/env python3
"""Zero-dependency linter for Chinese executive/operational PPT copy.

Supports .md, .txt, .html, and .pptx (both slides and speaker notes).
Loads external JSON rule packs (e.g. core, retail-ops, or custom JSON files)
and supports term/pattern/category allowlists plus inline ignore markers.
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
from typing import Dict, Iterable, List, Sequence, Tuple

DEFAULT_RULES_DIR = Path(__file__).resolve().parents[1] / "rules"
DEFAULT_ALLOWLIST_FILENAME = ".ppt-wording-allowlist.json"
INLINE_IGNORE_RE = re.compile(
    r"(?:<!--\s*ppt-guard\s*:\s*ignore\s*-->|\[\s*ppt-guard\s*:\s*ignore\s*\]|#\s*ppt-guard\s*:\s*ignore\b)",
    re.IGNORECASE,
)
_HTML_IGNORE_SENTINEL = " __PPT_GUARD_IGNORE__ "


@dataclass(frozen=True)
class TextBlock:
    location: str
    text: str
    is_note: bool = False
    ignored: bool = False


@dataclass(frozen=True)
class Finding:
    file: str
    location: str
    severity: str  # "error" or "warn"
    pack: str
    category: str
    matched: str
    suggestion: str
    snippet: str


@dataclass(frozen=True)
class Rule:
    pack: str
    category: str
    pattern: re.Pattern[str]
    suggestion: str
    severity: str = "error"


@dataclass(frozen=True)
class Allowlist:
    terms: frozenset[str] = frozenset()
    patterns: Tuple[re.Pattern[str], ...] = ()
    categories: frozenset[str] = frozenset()

    def is_category_ignored(self, category: str) -> bool:
        return category in self.categories

    def is_match_allowed(self, text: str, matched: str, start: int, end: int) -> bool:
        if matched in self.terms or matched.lower() in self.terms:
            return True
        for pat in self.patterns:
            for m in pat.finditer(text):
                # Suppress when the allowed pattern overlaps the flagged span.
                if m.start() <= start and end <= m.end():
                    return True
        return False


def _parse_regex_flags(flags_str: str) -> int:
    flag_val = 0
    for ch in flags_str.lower():
        if ch == "i":
            flag_val |= re.IGNORECASE
        elif ch == "m":
            flag_val |= re.MULTILINE
        elif ch == "s":
            flag_val |= re.DOTALL
    return flag_val


def load_rule_pack(pack_path: Path) -> Tuple[str, str, List[Rule]]:
    """Load a single external JSON rule pack file."""
    if not pack_path.exists() or not pack_path.is_file():
        raise FileNotFoundError(f"Rule pack file not found: {pack_path}")

    try:
        data = json.loads(pack_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"Invalid rule pack JSON ({pack_path}): {exc}") from exc

    if not isinstance(data, dict) or not isinstance(data.get("rules"), list):
        raise ValueError(f"Rule pack {pack_path} must be a JSON object with a 'rules' list")

    pack_name = str(data.get("name") or pack_path.stem).strip()
    description = str(data.get("description") or "").strip()
    rules: List[Rule] = []

    for idx, entry in enumerate(data["rules"]):
        if not isinstance(entry, dict):
            raise ValueError(f"Rule #{idx} in {pack_path} must be an object")
        category = str(entry.get("category") or "").strip()
        if not category:
            raise ValueError(f"Rule #{idx} in {pack_path} missing 'category'")
        severity = str(entry.get("severity") or "error").strip().lower()
        if severity not in {"error", "warn"}:
            raise ValueError(f"Rule #{idx} in {pack_path} has invalid severity: {severity!r}")

        if "literals" in entry:
            suggestion = str(entry.get("suggestion") or "").strip()
            literals = entry["literals"]
            if not isinstance(literals, list):
                raise ValueError(f"Rule #{idx} in {pack_path}: 'literals' must be a list")
            for term in sorted((str(t) for t in literals if str(t)), key=len, reverse=True):
                rules.append(
                    Rule(
                        pack=pack_name,
                        category=category,
                        pattern=re.compile(re.escape(term)),
                        suggestion=suggestion,
                        severity=severity,
                    )
                )

        if "replacements" in entry:
            repl = entry["replacements"]
            if not isinstance(repl, dict):
                raise ValueError(f"Rule #{idx} in {pack_path}: 'replacements' must be an object")
            for term, suggestion in sorted(
                ((str(k), str(v)) for k, v in repl.items() if str(k)),
                key=lambda item: len(item[0]),
                reverse=True,
            ):
                rules.append(
                    Rule(
                        pack=pack_name,
                        category=category,
                        pattern=re.compile(re.escape(term)),
                        suggestion=suggestion,
                        severity=severity,
                    )
                )

        if "pattern" in entry:
            raw_pat = str(entry["pattern"])
            suggestion = str(entry.get("suggestion") or "").strip()
            flags = _parse_regex_flags(str(entry.get("flags") or ""))
            try:
                compiled = re.compile(raw_pat, flags)
            except re.error as exc:
                raise ValueError(f"Invalid regex in {pack_path} rule #{idx}: {exc}") from exc
            rules.append(
                Rule(
                    pack=pack_name,
                    category=category,
                    pattern=compiled,
                    suggestion=suggestion,
                    severity=severity,
                )
            )

    return pack_name, description, rules


def list_builtin_packs(rules_dir: Path = DEFAULT_RULES_DIR) -> List[Dict[str, object]]:
    """Return metadata for all built-in rule packs in ``rules/``."""
    if not rules_dir.exists():
        return []
    packs: List[Dict[str, object]] = []
    files = sorted(rules_dir.glob("*.json"), key=lambda p: (p.stem != "core", p.stem))
    for path in files:
        name, desc, rules = load_rule_pack(path)
        packs.append(
            {
                "name": name,
                "description": desc,
                "rule_count": len(rules),
                "path": str(path),
            }
        )
    return packs


def build_rules(
    packs: Sequence[str] = ("core",),
    rules_dir: Path = DEFAULT_RULES_DIR,
) -> List[Rule]:
    """Load and merge one or more rule packs (built-in names, 'all', or JSON file paths)."""
    requested: List[str] = []
    for item in packs:
        for part in str(item).split(","):
            cleaned = part.strip()
            if cleaned:
                requested.append(cleaned)
    if not requested:
        requested = ["core"]

    resolved_paths: List[Path] = []
    seen: set[Path] = set()

    def _add_path(p: Path) -> None:
        rp = p.resolve()
        if rp not in seen:
            seen.add(rp)
            resolved_paths.append(rp)

    for token in requested:
        if token.lower() == "all":
            if not rules_dir.exists():
                raise FileNotFoundError(f"Built-in rules directory not found: {rules_dir}")
            for p in sorted(rules_dir.glob("*.json"), key=lambda x: (x.stem != "core", x.stem)):
                _add_path(p)
            continue

        direct = Path(token)
        if direct.exists() and direct.is_file():
            _add_path(direct)
            continue

        builtin = rules_dir / f"{token}.json"
        if builtin.exists() and builtin.is_file():
            _add_path(builtin)
            continue

        available = ", ".join(p.stem for p in sorted(rules_dir.glob("*.json"))) if rules_dir.exists() else "(none)"
        raise ValueError(
            f"Unknown rule pack '{token}'. Built-in packs: {available}; or pass a path to a .json pack file."
        )

    all_rules: List[Rule] = []
    for path in resolved_paths:
        _, _, pack_rules = load_rule_pack(path)
        all_rules.extend(pack_rules)
    return all_rules


def load_allowlist(
    allowlist_path: Path | None = None,
    *,
    extra_terms: Sequence[str] = (),
    extra_categories: Sequence[str] = (),
) -> Allowlist:
    """Load allowlist terms, context regex patterns, and ignored categories."""
    terms: set[str] = set()
    patterns: List[re.Pattern[str]] = []
    categories: set[str] = set()

    if allowlist_path is not None:
        if not allowlist_path.exists() or not allowlist_path.is_file():
            raise FileNotFoundError(f"Allowlist file not found: {allowlist_path}")
        try:
            data = json.loads(allowlist_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError(f"Invalid allowlist JSON ({allowlist_path}): {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError(f"Allowlist {allowlist_path} must be a JSON object")

        raw_terms = data.get("terms") or []
        if not isinstance(raw_terms, list):
            raise ValueError("Allowlist 'terms' must be a list of strings")
        for t in raw_terms:
            val = str(t).strip()
            if val:
                terms.add(val)
                terms.add(val.lower())

        raw_patterns = data.get("patterns") or []
        if not isinstance(raw_patterns, list):
            raise ValueError("Allowlist 'patterns' must be a list of regex strings")
        for pat in raw_patterns:
            pat_str = str(pat).strip()
            if not pat_str:
                continue
            try:
                patterns.append(re.compile(pat_str))
            except re.error as exc:
                raise ValueError(f"Invalid regex in allowlist 'patterns' ({pat_str!r}): {exc}") from exc

        raw_cats = data.get("categories") or []
        if not isinstance(raw_cats, list):
            raise ValueError("Allowlist 'categories' must be a list of strings")
        for c in raw_cats:
            c_val = str(c).strip()
            if c_val:
                categories.add(c_val)

    for item in extra_terms:
        for part in str(item).split(","):
            val = part.strip()
            if val:
                terms.add(val)
                terms.add(val.lower())

    for item in extra_categories:
        for part in str(item).split(","):
            val = part.strip()
            if val:
                categories.add(val)

    return Allowlist(
        terms=frozenset(terms),
        patterns=tuple(patterns),
        categories=frozenset(categories),
    )


def _detect_and_strip_inline_ignore(text: str) -> Tuple[str, bool]:
    ignored = False
    if _HTML_IGNORE_SENTINEL.strip() in text:
        ignored = True
        text = text.replace(_HTML_IGNORE_SENTINEL.strip(), " ")
    if INLINE_IGNORE_RE.search(text):
        ignored = True
        text = INLINE_IGNORE_RE.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip(), ignored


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

        stripped_no_ignore, line_ignored = _detect_and_strip_inline_ignore(stripped)
        if not stripped_no_ignore:
            continue

        if stripped_no_ignore.startswith("|") and stripped_no_ignore.endswith("|"):
            cells = [c.strip() for c in stripped_no_ignore.strip("|").split("|")]
            for col_idx, cell in enumerate(cells, start=1):
                clean = _strip_md_syntax(cell)
                if clean:
                    blocks.append(
                        TextBlock(location=f"L{idx}:C{col_idx}", text=clean, ignored=line_ignored)
                    )
            continue

        clean = _strip_md_syntax(stripped_no_ignore)
        if clean:
            blocks.append(TextBlock(location=f"L{idx}", text=clean, ignored=line_ignored))
    return blocks


def _clean_html_text(fragment: str) -> Tuple[str, bool]:
    txt = re.sub(r"<[^>]+>", " ", fragment)
    txt = re.sub(r"\s+", " ", html_mod.unescape(txt)).strip()
    return _detect_and_strip_inline_ignore(txt)


def extract_html_blocks(path: Path) -> List[TextBlock]:
    raw = path.read_text(encoding="utf-8")
    # Preserve explicit inline ignore comments before removing regular HTML comments.
    cleaned = re.sub(
        r"<!--\s*ppt-guard\s*:\s*ignore\s*-->",
        _HTML_IGNORE_SENTINEL,
        raw,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"<!--[\s\S]*?-->", " ", cleaned)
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
            note_text, is_ignored = _clean_html_text(match.group(1))
            if note_text:
                note_idx += 1
                blocks.append(
                    TextBlock(
                        location=f"{prefix} Note #{note_idx}",
                        text=note_text,
                        is_note=True,
                        ignored=is_ignored,
                    )
                )
            return " "

        body_chunk = notes_re.sub(_collect_note, chunk)
        part_idx = 0
        for part in block_tags.split(body_chunk):
            txt, is_ignored = _clean_html_text(part)
            if txt:
                part_idx += 1
                blocks.append(
                    TextBlock(
                        location=f"{prefix} #{part_idx}",
                        text=txt,
                        is_note=False,
                        ignored=is_ignored,
                    )
                )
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
                clean, is_ignored = _detect_and_strip_inline_ignore(para)
                if clean:
                    blocks.append(
                        TextBlock(
                            location=f"Slide {slide_no} P{idx}",
                            text=clean,
                            is_note=False,
                            ignored=is_ignored,
                        )
                    )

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
                clean, is_ignored = _detect_and_strip_inline_ignore(para)
                if clean:
                    blocks.append(
                        TextBlock(
                            location=f"Note {note_no} P{idx}",
                            text=clean,
                            is_note=True,
                            ignored=is_ignored,
                        )
                    )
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
    allowlist: Allowlist | None = None,
) -> List[Finding]:
    active_allowlist = allowlist or Allowlist()
    findings: List[Finding] = []

    for block in blocks:
        if block.ignored:
            continue

        candidates: List[Tuple[int, int, Rule, str]] = []
        for rule in rules:
            if active_allowlist.is_category_ignored(rule.category):
                continue
            for match in rule.pattern.finditer(block.text):
                start, end = match.span()
                matched_text = match.group(0)
                if active_allowlist.is_match_allowed(block.text, matched_text, start, end):
                    continue
                candidates.append((start, end, rule, matched_text))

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
                        pack=rule.pack,
                        category=rule.category,
                        matched=matched_text,
                        suggestion=rule.suggestion,
                        snippet=_make_snippet(block.text, start, end),
                    ),
                )
            )
        accepted.sort(key=lambda item: item[0])
        findings.extend(f for _, f in accepted)

        if (
            check_length
            and not block.is_note
            and max_chars > 0
            and not active_allowlist.is_category_ignored("block_length")
        ):
            length = _visible_char_count(block.text)
            if length > max_chars:
                findings.append(
                    Finding(
                        file=file_label,
                        location=block.location,
                        severity="warn",
                        pack="core",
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
            f"[{tag}] {f.file} ({f.location}) <{f.pack}/{f.category}> 命中「{f.matched}」 -> {f.suggestion}"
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
    parser.add_argument("paths", nargs="*", help="待检查的文件或目录路径")
    parser.add_argument(
        "--pack",
        action="append",
        default=None,
        help="规则包名称或自定义 JSON 路径，支持逗号分隔或重复传入（默认 core；可选 retail-ops、all）",
    )
    parser.add_argument(
        "--list-packs",
        action="store_true",
        help="列出内置规则包及规则数并退出",
    )
    parser.add_argument(
        "--allowlist",
        type=str,
        default=None,
        help=f"白名单 JSON 文件路径（默认自动加载当前目录 {DEFAULT_ALLOWLIST_FILENAME}，如存在）",
    )
    parser.add_argument(
        "--no-allowlist",
        action="store_true",
        help="忽略当前目录默认白名单文件",
    )
    parser.add_argument(
        "--allow",
        action="append",
        default=[],
        help="临时豁免词（支持逗号分隔或重复传入，如 --allow 聚焦,迭代）",
    )
    parser.add_argument(
        "--ignore-category",
        action="append",
        default=[],
        help="临时忽略指定规则类别（如 --ignore-category block_length）",
    )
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

    if args.list_packs:
        packs = list_builtin_packs()
        if args.format == "json":
            print(json.dumps(packs, ensure_ascii=False, indent=2))
        else:
            for item in packs:
                print(f"{item['name']:<14} ({item['rule_count']} rules)  {item['description']}")
        return 0

    if not args.paths:
        parser.error("the following arguments are required: paths (or use --list-packs)")

    selected_packs = args.pack if args.pack else ["core"]

    allowlist_file: Path | None = None
    if not args.no_allowlist:
        if args.allowlist:
            allowlist_file = Path(args.allowlist)
        else:
            default_al = Path.cwd() / DEFAULT_ALLOWLIST_FILENAME
            if default_al.is_file():
                allowlist_file = default_al

    all_findings: List[Finding] = []
    try:
        rules = build_rules(selected_packs)
        allowlist = load_allowlist(
            allowlist_file,
            extra_terms=args.allow,
            extra_categories=args.ignore_category,
        )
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
                    allowlist=allowlist,
                )
            )
    except (FileNotFoundError, ValueError, zipfile.BadZipFile, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        payload = {
            "summary": {
                "packs": selected_packs,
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
