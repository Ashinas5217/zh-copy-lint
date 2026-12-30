import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import lint_ppt_copy as linter  # noqa: E402


SLIDE_XML_TEMPLATE = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
       xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld><p:spTree><p:sp><p:txBody>
    {paragraphs}
  </p:txBody></p:sp></p:spTree></p:cSld>
</p:sld>
"""

NOTES_XML_TEMPLATE = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
         xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld><p:spTree><p:sp><p:txBody>
    {paragraphs}
  </p:txBody></p:sp></p:spTree></p:cSld>
</p:notes>
"""


def _make_p(text: str) -> str:
    return f"<a:p><a:r><a:t>{text}</a:t></a:r></a:p>"


def _create_sample_pptx(dest: Path, slide_texts: list[str], note_texts: list[str]) -> None:
    with zipfile.ZipFile(dest, "w") as zf:
        zf.writestr(
            "ppt/slides/slide1.xml",
            SLIDE_XML_TEMPLATE.format(paragraphs="".join(_make_p(t) for t in slide_texts)),
        )
        zf.writestr(
            "ppt/notesSlides/notesSlide1.xml",
            NOTES_XML_TEMPLATE.format(paragraphs="".join(_make_p(t) for t in note_texts)),
        )


class TestLintPptCopy(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = linter.build_rules()

    def test_clean_operational_copy_passes(self) -> None:
        blocks = [
            linter.TextBlock("Slide 1", "区域年度排名 12/30，4 个月进入前 30%"),
            linter.TextBlock("Slide 2", "店长培养 8 人，店均资质升至 1.15"),
            linter.TextBlock("Slide 3", "原料损耗率下降 0.50%，均在合理区间内"),
            linter.TextBlock("Slide 4", "两个班次漏扫码，晚间扫出红码"),
            linter.TextBlock("Slide 5", "导出 demo.pptx 与 app 检查正常"),
        ]
        findings = linter.lint_blocks("clean.md", blocks, self.rules, max_chars=30)
        self.assertEqual(findings, [])

    def test_catches_ai_jargon_and_exaggeration(self) -> None:
        blocks = [
            linter.TextBlock("L1", "通过数据赋能形成闭环，稳步向好全面占优"),
        ]
        findings = linter.lint_blocks("bad.md", blocks, self.rules, check_length=False)
        matched = {f.matched for f in findings}
        self.assertTrue({"赋能", "闭环", "稳步向好", "全面占优"}.issubset(matched))

    def test_compound_term_does_not_double_match(self) -> None:
        blocks = [linter.TextBlock("L1", "每月 15 日开展根因分析")]
        findings = linter.lint_blocks("dedup.md", blocks, self.rules, check_length=False)
        matched = [f.matched for f in findings]
        self.assertEqual(matched, ["根因分析"])

    def test_catches_hedging_labels_and_invented_terms(self) -> None:
        blocks = [
            linter.TextBlock("L1", "备货占台无区隔，导致扫码走形式触发红码（仍以人工核对为准）"),
            linter.TextBlock("L2", "员工责任心不足，随手搞一下并留空"),
        ]
        findings = linter.lint_blocks("invented.md", blocks, self.rules, check_length=False)
        matched = {f.matched for f in findings}
        self.assertTrue(
            {
                "备货占台无区隔",
                "扫码走形式",
                "触发红码",
                "仍以人工核对为准",
                "责任心不足",
                "搞一下",
                "留空",
            }.issubset(matched)
        )

    def test_catches_footnotes_units_and_tech_leaks(self) -> None:
        blocks = [
            linter.TextBlock("L1", "损耗下降 0.50pp（来源：月度表，按月度算术平均）"),
            linter.TextBlock("L2", "通过机位初筛与识别提速实现 15 店全覆与晚班 6 项"),
            linter.TextBlock("L3", "华东区 A 组（总监：某人）"),
        ]
        findings = linter.lint_blocks("leaks.md", blocks, self.rules, check_length=False)
        cats = {f.category for f in findings}
        matched = {f.matched for f in findings}
        self.assertIn("unit_style", cats)
        self.assertIn("footnote_leak", cats)
        self.assertIn("tech_or_abbrev", cats)
        self.assertIn("15 店全覆", matched)
        self.assertIn("晚班 6 项", matched)

    def test_length_warning_only_for_slides_not_notes(self) -> None:
        long_text = "一" * 35
        blocks = [
            linter.TextBlock("Slide 1", long_text, is_note=False),
            linter.TextBlock("Note 1", long_text, is_note=True),
        ]
        findings = linter.lint_blocks("len.pptx", blocks, self.rules, max_chars=30)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].severity, "warn")
        self.assertEqual(findings[0].location, "Slide 1")

    def test_html_extraction_ignores_script_style_comments_and_marks_notes(self) -> None:
        long_note = "这是一段用于口头讲解的书面化演讲者备注，字数超过三十字但应当跳过字数警告仅做措辞检查。"
        html_doc = f"""<!doctype html><html><head><title>执行摘要</title><style>.赋能{{color:red}}</style></head>
        <body>
          <!-- 注释里的闭环不应报错 -->
          <section>
            <h2>执行摘要</h2>
            <p>通过拉群接龙推进整改</p>
            <aside class="notes">{long_note}</aside>
          </section>
          <script>const x = "闭环";</script>
        </body></html>"""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "deck.html"
            p.write_text(html_doc, encoding="utf-8")
            blocks = linter.extract_blocks(p)
            findings = linter.lint_blocks(str(p), blocks, self.rules, max_chars=30)
            matched = {f.matched for f in findings}
            self.assertEqual(matched, {"执行摘要", "拉群接龙"})

    def test_pptx_slides_and_speaker_notes_linting(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "demo.pptx"
            _create_sample_pptx(
                p,
                slide_texts=["扩张质量对比", "受微生物抽检拖累，排名下降 2 个百分点"],
                note_texts=["1", "接手时非常缺人，老店长边干边带才顶得住。"],
            )
            blocks = linter.extract_blocks(p)
            findings = linter.lint_blocks(str(p), blocks, self.rules, max_chars=30)
            matched = {f.matched for f in findings}
            self.assertIn("扩张质量", matched)
            self.assertIn("受微生物抽检拖累", matched)
            self.assertIn("个百分点", matched)
            self.assertIn("非常缺人", matched)
            self.assertIn("边干边带", matched)
            self.assertIn("顶得住", matched)

    def test_cli_strict_and_json_output(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.md"
            bad.write_text("# 年度经营结论\n\n- 压降损耗 0.50pp\n", encoding="utf-8")
            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "lint_ppt_copy.py"),
                    str(bad),
                    "--format",
                    "json",
                    "--strict",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(proc.returncode, 1)
            data = json.loads(proc.stdout)
            self.assertGreaterEqual(data["summary"]["errors"], 3)

    def test_cli_missing_path_exits_cleanly_with_code_2(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "lint_ppt_copy.py"), "nonexistent_file_xyz.md"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("Path not found", proc.stderr)


if __name__ == "__main__":
    unittest.main()
