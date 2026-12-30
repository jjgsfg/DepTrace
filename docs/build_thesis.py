"""Build the DUT-format thesis DOCX from lightweight Markdown sources.

Usage:
    python docs/build_thesis.py
    python docs/build_thesis.py --pages docs/toc_pages.json

The build intentionally uses static TOC entries whose page numbers are filled
by ``docs/map_toc_pages.py`` after a PDF conversion pass.  This avoids relying
on a GUI application being open just to update a Word field.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import thesis_assets as assets  # noqa: E402

BODY_EAST = "宋体"
BODY_LATIN = "Times New Roman"
HEAD_EAST = "黑体"
CODE_FONT = "Consolas"
BLACK = RGBColor(0, 0, 0)

SOURCE_FILES = [
    "00_intro.md",
    "01_foundations.md",
    "02_requirements.md",
    "03_design.md",
    "04_implementation.md",
    "05_testing.md",
    "06_experiments.md",
    "07_conclusion.md",
    "08_appendix.md",
    "09_ack.md",
]
FRONT_ENTRIES = ["摘要", "Abstract", "目录"]


def _insert_before_tag(parent, child, tags: list[str]) -> None:
    """Insert an XML child before the first matching following sibling."""

    targets = {qn(tag) for tag in tags}
    for index, existing in enumerate(parent):
        if existing.tag in targets:
            parent.insert(index, child)
            return
    parent.append(child)


def set_run_font(run, *, east: str = BODY_EAST, latin: str = BODY_LATIN, size: float = 12,
                 bold: bool = False, italic: bool = False, color: RGBColor = BLACK) -> None:
    run.font.name = latin
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.rFonts
    rfonts.set(qn("w:ascii"), latin)
    rfonts.set(qn("w:hAnsi"), latin)
    rfonts.set(qn("w:eastAsia"), east)
    rfonts.set(qn("w:cs"), latin)


def set_paragraph_text(p, text: str, *, east: str, latin: str, size: float, bold: bool = False,
                       italic: bool = False) -> None:
    p.clear() if hasattr(p, "clear") else None
    run = p.add_run(text)
    set_run_font(run, east=east, latin=latin, size=size, bold=bold, italic=italic)


def latex_inline_to_text(text: str) -> str:
    """Turn simple inline LaTeX seen in the source into readable Unicode."""

    def convert(match: re.Match[str]) -> str:
        value = match.group(1)
        replacements = {
            r"\text{history\_days}": "history_days",
            r"\text{horizon\_days}": "horizon_days",
            r"\text{train}": "train",
            r"\text{label}": "label",
            r"\Delta": "Δ",
            r"\lambda": "λ",
            r"\le": "≤",
            r"\geq": "≥",
            r"\in": "∈",
            r"\rightarrow": "→",
            r"\times": "×",
            r"\lceil": "⌈",
            r"\rceil": "⌉",
            r"\sum": "Σ",
            r"\log": "log",
            r"\max": "max",
            r"\,": "",
            r"\;": "",
        }
        for old, new in replacements.items():
            value = value.replace(old, new)
        value = re.sub(r"\\text\{([^}]*)\}", r"\1", value)
        value = re.sub(r"\^\{([^}]*)\}", lambda m: "^(%s)" % m.group(1), value)
        value = re.sub(r"_\{([^}]*)\}", lambda m: "_%s" % m.group(1), value)
        value = value.replace("{", "").replace("}", "")
        return value

    return re.sub(r"\\\((.*?)\\\)", convert, text)


def _fmt_number_sequence(numbers: list[int]) -> str:
    numbers = sorted(set(numbers))
    if not numbers:
        return ""
    ranges: list[str] = []
    start = previous = numbers[0]
    for value in numbers[1:]:
        if value == previous + 1:
            previous = value
            continue
        ranges.append(str(start) if start == previous else f"{start}-{previous}")
        start = previous = value
    ranges.append(str(start) if start == previous else f"{start}-{previous}")
    return "[" + ",".join(ranges) + "]"


INLINE_RE = re.compile(
    r"(\{\{cite:[^}]+\}\}|\{\{(?:fig|tab|eq):[^}]+\}\}|`[^`]+`|\*\*[^*]+\*\*)"
)


def add_inline_runs(p, text: str, *, size: float = 12, east: str = BODY_EAST,
                    latin: str = BODY_LATIN, citation_order: dict[str, int],
                    ref_numbers: dict[str, str], base_bold: bool = False) -> None:
    text = latex_inline_to_text(text)
    for part in INLINE_RE.split(text):
        if not part:
            continue
        if part.startswith("{{cite:"):
            keys = [key.strip() for key in part[7:-2].split(",") if key.strip()]
            numbers = [citation_order[key] for key in keys if key in citation_order]
            run = p.add_run(_fmt_number_sequence(numbers))
            set_run_font(run, east=east, latin=latin, size=size, bold=base_bold)
            run.font.superscript = True
        elif part.startswith("{{fig:") or part.startswith("{{tab:") or part.startswith("{{eq:"):
            kind = part[2:5]
            key = part[7:-2]
            value = ref_numbers.get(key, "?")
            prefix = {"fig": "图", "tab": "表", "eq": "式"}[kind]
            rendered = f"{prefix}（{value}）" if kind == "eq" else f"{prefix}{value}"
            run = p.add_run(rendered)
            set_run_font(run, east=east, latin=latin, size=size, bold=base_bold)
        elif part.startswith("`") and part.endswith("`"):
            run = p.add_run(part[1:-1])
            set_run_font(run, east=east, latin=CODE_FONT, size=max(8.5, size - 1.5), bold=base_bold)
        elif part.startswith("**") and part.endswith("**"):
            run = p.add_run(part[2:-2])
            set_run_font(run, east=east, latin=latin, size=size, bold=True)
        else:
            run = p.add_run(part)
            set_run_font(run, east=east, latin=latin, size=size, bold=base_bold)


def parse_markdown(path: Path) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    paragraph: list[str] = []
    code: list[str] | None = None
    code_language = ""

    def flush_paragraph() -> None:
        nonlocal paragraph
        if paragraph:
            blocks.append({"kind": "para", "text": "".join(paragraph).strip()})
            paragraph = []

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.rstrip()
        if code is not None:
            if line.startswith("```"):
                blocks.append({"kind": "code", "language": code_language, "text": "\n".join(code)})
                code = None
                code_language = ""
            else:
                code.append(line)
            continue
        if line.startswith("```"):
            flush_paragraph()
            code = []
            code_language = line.strip("`").strip()
            continue
        if not line.strip():
            flush_paragraph()
            continue
        if line.startswith("# "):
            flush_paragraph()
            blocks.append({"kind": "h1", "text": line[2:].strip()})
        elif line.startswith("## "):
            flush_paragraph()
            blocks.append({"kind": "h2", "text": line[3:].strip()})
        elif line.startswith("### "):
            flush_paragraph()
            blocks.append({"kind": "h3", "text": line[4:].strip()})
        elif line.startswith("@@FIG:"):
            flush_paragraph()
            blocks.append({"kind": "figure", "key": line[6:].strip()})
        elif line.startswith("@@TABLE:"):
            flush_paragraph()
            blocks.append({"kind": "table", "key": line[8:].strip()})
        elif line.startswith("@@EQ:"):
            flush_paragraph()
            blocks.append({"kind": "equation", "key": line[5:].strip()})
        elif line.startswith("{{FIG:") and line.endswith("}}"):
            flush_paragraph()
            blocks.append({"kind": "figure", "key": line[6:-2].strip()})
        elif line.startswith("{{TABLE:") and line.endswith("}}"):
            flush_paragraph()
            blocks.append({"kind": "table", "key": line[8:-2].strip()})
        elif line.startswith("{{EQ:") and line.endswith("}}"):
            flush_paragraph()
            blocks.append({"kind": "equation", "key": line[5:-2].strip()})
        else:
            paragraph.append(line)
    if code is not None:
        raise ValueError(f"unclosed code fence in {path}")
    flush_paragraph()
    return blocks


def load_blocks() -> list[dict[str, Any]]:
    combined: list[dict[str, Any]] = []
    for filename in SOURCE_FILES:
        blocks = parse_markdown(HERE / "thesis" / filename)
        if filename == "07_conclusion.md":
            combined.extend(blocks)
            combined.append({"kind": "references_heading"})
            combined.append({"kind": "references"})
        else:
            combined.extend(blocks)
    return combined


def assigned_assets(blocks: list[dict[str, Any]]) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    figure_numbers: dict[str, str] = {}
    table_numbers: dict[str, str] = {}
    equation_numbers: dict[str, str] = {}
    chapter = ""
    counts = {"figure": 0, "table": 0, "equation": 0}
    for block in blocks:
        kind = block["kind"]
        if kind == "h1":
            title = block["text"]
            if title.startswith("附录A"):
                chapter = "A"
            else:
                match = re.match(r"^(\d+)\s", title)
                chapter = match.group(1) if match else ""
            counts = {"figure": 0, "table": 0, "equation": 0}
        elif kind == "h3":
            pass
        elif kind in {"figure", "table", "equation"}:
            if not chapter:
                raise ValueError(f"asset {kind} before numbered chapter: {block}")
            counts[kind] += 1
            number = f"{chapter}.{counts[kind]}"
            mapping = {"figure": figure_numbers, "table": table_numbers, "equation": equation_numbers}[kind]
            mapping[block["key"]] = number
    return figure_numbers, table_numbers, equation_numbers


def collect_citation_order(blocks: list[dict[str, Any]]) -> tuple[dict[str, int], list[str]]:
    order: dict[str, int] = {}
    sequence: list[str] = []
    for block in blocks:
        if "text" not in block:
            continue
        for match in re.finditer(r"\{\{cite:([^}]+)\}\}", block["text"]):
            for key in (item.strip() for item in match.group(1).split(",")):
                if key not in assets.REFERENCES:
                    raise KeyError(f"unknown citation key: {key}")
                if key not in order:
                    order[key] = len(order) + 1
                    sequence.append(key)
    return order, sequence


def toc_entries_from_blocks(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    entries = [{"level": 1, "text": text, "front": True} for text in FRONT_ENTRIES]
    chapter = ""
    for block in blocks:
        if block["kind"] == "h1":
            entries.append({"level": 1, "text": block.get("text", "参考文献"), "front": False})
        elif block["kind"] == "h2":
            entries.append({"level": 2, "text": block["text"], "front": False})
    return entries


def _clear_paragraph(p) -> None:
    p.clear() if hasattr(p, "clear") else None


def configure_page(section, *, header_footer: bool) -> None:
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(3.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    section.header_distance = Cm(2.5)
    section.footer_distance = Cm(2.0) if header_footer else Cm(1.5)


def add_bottom_border(paragraph, *, size: int = 6) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    pbdr = ppr.find(qn("w:pBdr"))
    if pbdr is None:
        pbdr = OxmlElement("w:pBdr")
        _insert_before_tag(
            ppr,
            pbdr,
            ["w:shd", "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap",
            "w:overflowPunct", "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN",
            "w:bidi", "w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind",
            "w:contextualSpacing", "w:mirrorIndents", "w:suppressOverlap", "w:jc",
            "w:textDirection", "w:textAlignment", "w:textboxTightWrap", "w:outlineLvl",
            "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr", "w:pPrChange"],
        )
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), "000000")
    pbdr.append(bottom)


def add_cell_border(cell, *, edge: str, size: int = 8, val: str = "single") -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    borders = tcpr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        _insert_before_tag(
            tcpr, borders, ["w:shd", "w:noWrap", "w:tcMar", "w:textDirection", "w:tcFitText",
            "w:vAlign", "w:hideMark", "w:headers", "w:cellIns", "w:cellDel",
            "w:cellMerge", "w:tcPrChange"],
        )
    element = OxmlElement(f"w:{edge}")
    element.set(qn("w:val"), val)
    if val != "nil":
        element.set(qn("w:sz"), str(size))
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "000000")
    existing = borders.find(qn(f"w:{edge}"))
    if existing is not None:
        borders.remove(existing)
    order = ["top", "left", "bottom", "right", "insideH", "insideV", "tl2br", "tr2bl"]
    following = [f"w:{name}" for name in order[order.index(edge) + 1 :]]
    _insert_before_tag(borders, element, following)


def shade_cell(cell, fill: str) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    existing = tcpr.find(qn("w:shd"))
    if existing is not None:
        tcpr.remove(existing)
    _insert_before_tag(
        tcpr, shd, ["w:noWrap", "w:tcMar", "w:textDirection", "w:tcFitText", "w:vAlign",
        "w:hideMark", "w:headers", "w:cellIns", "w:cellDel", "w:cellMerge", "w:tcPrChange",
        ],
    )


def set_repeat_header(row) -> None:
    trpr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    cant_split.set(qn("w:val"), "true")
    _insert_before_tag(
        trpr, cant_split, ["w:trHeight", "w:tblHeader", "w:tblCellSpacing", "w:jc",
        "w:hidden", "w:ins", "w:del", "w:trPrChange"],
    )
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    existing = trpr.find(qn("w:tblHeader"))
    if existing is not None:
        trpr.remove(existing)
    _insert_before_tag(
        trpr, header, ["w:tblCellSpacing", "w:jc", "w:hidden", "w:ins", "w:del", "w:trPrChange"],
    )


def set_cant_split(row) -> None:
    trpr = row._tr.get_or_add_trPr()
    existing = trpr.find(qn("w:cantSplit"))
    if existing is not None:
        return
    cant_split = OxmlElement("w:cantSplit")
    cant_split.set(qn("w:val"), "true")
    _insert_before_tag(
        trpr, cant_split, ["w:trHeight", "w:tblHeader", "w:tblCellSpacing", "w:jc",
        "w:hidden", "w:ins", "w:del", "w:trPrChange"],
    )


def set_page_number_format(section, *, fmt: str, start: int = 1) -> None:
    sectpr = section._sectPr
    existing = sectpr.find(qn("w:pgNumType"))
    if existing is not None:
        sectpr.remove(existing)
    pg = OxmlElement("w:pgNumType")
    pg.set(qn("w:fmt"), fmt)
    pg.set(qn("w:start"), str(start))
    sectpr.insert_element_before(
        pg,
        "w:cols",
        "w:formProt",
        "w:vAlign",
        "w:noEndnote",
        "w:titlePg",
        "w:textDirection",
        "w:bidi",
        "w:rtlGutter",
        "w:docGrid",
        "w:printerSettings",
        "w:sectPrChange",
    )


def configure_header(section, title: str) -> None:
    section.header.is_linked_to_previous = False
    header = section.header
    p = header.paragraphs[0]
    _clear_paragraph(p)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tabs = p.paragraph_format.tab_stops
    tabs.clear_all()
    run = p.add_run(title)
    set_run_font(run, east=BODY_EAST, latin=BODY_LATIN, size=10.5)
    add_bottom_border(p, size=6)


def configure_footer(section) -> None:
    section.footer.is_linked_to_previous = False
    p = section.footer.paragraphs[0]
    _clear_paragraph(p)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("- ")
    set_run_font(run, east=BODY_EAST, latin=BODY_LATIN, size=9)
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    field_run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    rfonts = OxmlElement("w:rFonts")
    for key, value in [("w:ascii", BODY_LATIN), ("w:hAnsi", BODY_LATIN), ("w:eastAsia", BODY_EAST)]:
        rfonts.set(qn(key), value)
    rpr.append(rfonts)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "18")
    rpr.append(sz)
    field_run.append(rpr)
    text = OxmlElement("w:t")
    text.text = "1"
    field_run.append(text)
    fld.append(field_run)
    p._p.append(fld)
    run2 = p.add_run(" -")
    set_run_font(run2, east=BODY_EAST, latin=BODY_LATIN, size=9)
    run2.font.color.rgb = BLACK


def set_style_fonts(document: Document) -> None:
    normal = document.styles["Normal"]
    normal.font.name = BODY_LATIN
    normal.font.size = Pt(12)
    normal.font.color.rgb = BLACK
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.rFonts
    rfonts.set(qn("w:ascii"), BODY_LATIN)
    rfonts.set(qn("w:hAnsi"), BODY_LATIN)
    rfonts.set(qn("w:eastAsia"), BODY_EAST)
    for name, size in [("Heading 1", 15), ("Heading 2", 14), ("Heading 3", 12)]:
        style = document.styles[name]
        style.font.name = BODY_LATIN
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = BLACK
        rpr = style.element.get_or_add_rPr()
        rfonts = rpr.rFonts
        rfonts.set(qn("w:ascii"), BODY_LATIN)
        rfonts.set(qn("w:hAnsi"), BODY_LATIN)
        rfonts.set(qn("w:eastAsia"), HEAD_EAST)


def add_page_break(doc: Document) -> None:
    paragraph = doc.add_paragraph()
    paragraph.add_run().add_break()


def add_cover(doc: Document) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("大连理工大学本科毕业设计（论文）")
    set_run_font(run, east="宋体", latin="Times New Roman", size=24, bold=True)

    for _ in range(2):
        blank = doc.add_paragraph()
        blank.paragraph_format.space_after = Pt(0)
        blank.paragraph_format.line_spacing = 1.0

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(8)
    title_lines = assets.TITLE_ZH.replace("Python开源库", "Python开源库\n").split("\n")
    run = p.add_run(title_lines[0])
    if len(title_lines) > 1:
        run.add_break()
        run.add_text(title_lines[1])
    set_run_font(run, east="华文中宋", latin="Times New Roman", size=22, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run(assets.TITLE_EN)
    set_run_font(run, east="Times New Roman", latin="Times New Roman", size=16, bold=True)

    for _ in range(2):
        doc.add_paragraph()

    rows = [
        ("学  院（系）：", "软件学院"),
        ("专        业：", "软件工程"),
        ("学生姓名：", "陈子杨"),
        ("学        号：", "20242081336"),
        ("指导教师：", "任志磊"),
        ("评阅教师：", ""),
        ("完成日期：", "2026年12月30日"),
        ("组员信息：", "1 人（独立完成）"),
    ]
    table = doc.add_table(rows=len(rows), cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    label_width, value_width = Cm(4.5), Cm(7.2)
    _set_table_widths(table, [4.5, 7.2])
    for index, (label, value) in enumerate(rows):
        row = table.rows[index]
        row.height = Cm(1.0)
        label_cell, value_cell = row.cells
        label_cell.width = label_width
        value_cell.width = value_width
        lp = label_cell.paragraphs[0]
        lp.alignment = WD_ALIGN_PARAGRAPH.LEFT
        lp.paragraph_format.first_line_indent = None
        lp.paragraph_format.line_spacing = 1.0
        lp.paragraph_format.space_before = Pt(0)
        lp.paragraph_format.space_after = Pt(0)
        lr = lp.add_run(label)
        set_run_font(lr, east="宋体", latin="Times New Roman", size=15)
        vp = value_cell.paragraphs[0]
        vp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        vp.paragraph_format.first_line_indent = None
        vp.paragraph_format.line_spacing = 1.0
        vp.paragraph_format.space_before = Pt(0)
        vp.paragraph_format.space_after = Pt(0)
        vr = vp.add_run(value)
        set_run_font(vr, east="宋体", latin="Times New Roman", size=15)
        add_cell_border(value_cell, edge="bottom", size=6)
        # Suppress all other cell borders explicitly.
        for edge in ("top", "left", "right"):
            add_cell_border(label_cell, edge=edge, val="nil")
            add_cell_border(value_cell, edge=edge, val="nil")
        label_cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        value_cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run("大 连 理 工 大 学")
    set_run_font(run, east="华文行楷", latin="Times New Roman", size=24, bold=True)
    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.paragraph_format.space_before = Pt(0)
    p2.paragraph_format.space_after = Pt(0)
    r2 = p2.add_run("Dalian University of Technology")
    set_run_font(r2, east="Times New Roman", latin="Times New Roman", size=11)


def body_paragraph(doc: Document, text: str, *, first_line: bool = True, size: float = 12,
                   east: str = BODY_EAST, latin: str = BODY_LATIN, bold: bool = False,
                   citation_order: dict[str, int] | None = None, ref_numbers: dict[str, str] | None = None) -> None:
    paragraph = doc.add_paragraph()
    fmt = paragraph.paragraph_format
    fmt.line_spacing = 1.25
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(0)
    fmt.first_line_indent = Pt(24) if first_line else None
    fmt.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    fmt.widow_control = True
    add_inline_runs(
        paragraph, text, size=size, east=east, latin=latin,
        citation_order=citation_order or {}, ref_numbers=ref_numbers or {}, base_bold=bold,
    )


def add_heading(doc: Document, text: str, level: int, *, page_break: bool = False,
                centered: bool = False, english: bool = False) -> None:
    paragraph = doc.add_paragraph(style=f"Heading {level}")
    fmt = paragraph.paragraph_format
    fmt.keep_with_next = True
    fmt.keep_together = True
    fmt.page_break_before = page_break
    fmt.line_spacing = 1.5
    fmt.first_line_indent = None
    fmt.space_before = Pt(0) if level == 1 else Pt(7.5 if level == 2 else 6)
    fmt.space_after = Pt(11) if level == 1 else Pt(0)
    fmt.alignment = WD_ALIGN_PARAGRAPH.CENTER if centered else WD_ALIGN_PARAGRAPH.LEFT
    size = 15 if level == 1 else 14 if level == 2 else 12
    run = paragraph.add_run(text)
    if english:
        set_run_font(run, east="Times New Roman", latin="Times New Roman", size=size, bold=False)
    else:
        set_run_font(run, east=HEAD_EAST, latin=BODY_LATIN, size=size, bold=True)


def add_front_heading(doc: Document, text: str, *, page_break: bool = False, english: bool = False) -> None:
    add_heading(doc, text, 1, page_break=page_break, centered=True, english=english)


def add_toc(doc: Document, entries: list[dict[str, Any]], pages: dict[str, str]) -> None:
    add_front_heading(doc, "目    录", page_break=True)
    for entry in entries:
        text = entry["text"]
        paragraph = doc.add_paragraph()
        fmt = paragraph.paragraph_format
        fmt.line_spacing = 1.25
        fmt.space_before = Pt(0)
        fmt.space_after = Pt(0)
        fmt.first_line_indent = None
        fmt.left_indent = Cm(0.74) if entry["level"] == 2 else None
        fmt.tab_stops.add_tab_stop(Cm(15.7), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        page = pages.get(text, "0")
        run = paragraph.add_run(f"{text}\t{page}")
        set_run_font(run, east=BODY_EAST, latin=BODY_LATIN, size=12, bold=entry["level"] == 1)


def _set_table_borders(table) -> None:
    tblpr = table._tbl.tblPr
    existing = tblpr.find(qn("w:tblBorders"))
    if existing is not None:
        tblpr.remove(existing)
    borders = OxmlElement("w:tblBorders")
    for edge, val, size in [
        ("top", "single", 12),
        ("bottom", "single", 12),
        ("left", "nil", 0),
        ("right", "nil", 0),
        ("insideH", "nil", 0),
        ("insideV", "nil", 0),
    ]:
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), val)
        if val != "nil":
            element.set(qn("w:sz"), str(size))
            element.set(qn("w:space"), "0")
            element.set(qn("w:color"), "000000")
        borders.append(element)
    _insert_before_tag(
        tblpr, borders, ["w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook",
        "w:tblCaption", "w:tblDescription", "w:tblPrChange"],
    )


def _set_table_widths(table, widths: list[float]) -> None:
    """Set fixed column widths in tblW/tblLayout/tblGrid.

    Setting only ``cell.width`` leaves the grid columns equal in Word and
    LibreOffice, so the visible table ignores the intended column proportions.
    """

    tbl = table._tbl
    tblpr = tbl.tblPr
    total_twips = int(round(sum(widths) * 566.929))
    tblw = tblpr.find(qn("w:tblW"))
    if tblw is None:
        tblw = OxmlElement("w:tblW")
        _insert_before_tag(
            tblpr, tblw, ["w:jc", "w:tblCellSpacing", "w:tblInd", "w:tblBorders", "w:shd",
                          "w:tblLayout", "w:tblCellMar", "w:tblLook", "w:tblCaption",
                          "w:tblDescription", "w:tblPrChange"],
        )
    tblw.set(qn("w:type"), "dxa")
    tblw.set(qn("w:w"), str(total_twips))
    layout = tblpr.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        _insert_before_tag(
            tblpr, layout, ["w:tblCellMar", "w:tblLook", "w:tblCaption",
                            "w:tblDescription", "w:tblPrChange"],
        )
    layout.set(qn("w:type"), "fixed")
    for grid_column, width in zip(tbl.tblGrid.gridCol_lst, widths):
        grid_column.set(qn("w:w"), str(int(round(width * 566.929))))
    for column, width in zip(table.columns, widths):
        for cell in column.cells:
            cell.width = Cm(width)


def add_table(doc: Document, spec: dict[str, Any], number: str) -> None:
    caption = doc.add_paragraph()
    fmt = caption.paragraph_format
    fmt.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fmt.first_line_indent = None
    fmt.space_before = Pt(6)
    fmt.space_after = Pt(3)
    fmt.line_spacing = 1.0
    fmt.keep_with_next = True
    run = caption.add_run(f"表{number}  {spec['caption']}")
    set_run_font(run, east=BODY_EAST, latin=BODY_LATIN, size=10.5)

    headers = spec["headers"]
    rows = spec["rows"]
    font_size = float(spec.get("font_size", 10.5))
    align = spec.get("align", "center")
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _set_table_borders(table)
    widths = spec["widths"]
    _set_table_widths(table, widths)

    for cell, header in zip(table.rows[0].cells, headers):
        cell.text = ""
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.first_line_indent = None
        paragraph.paragraph_format.line_spacing = 1.0
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(0)
        run = paragraph.add_run(header)
        set_run_font(run, east=BODY_EAST, latin=BODY_LATIN, size=font_size, bold=True)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        add_cell_border(cell, edge="bottom", size=6)
    set_repeat_header(table.rows[0])

    for row_index, row_values in enumerate(rows, start=1):
        row = table.rows[row_index]
        set_cant_split(row)
        for cell, value in zip(row.cells, row_values):
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT if align == "left" and len(headers) <= 5 else WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.first_line_indent = None
            paragraph.paragraph_format.line_spacing = 1.0
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(0)
            run = paragraph.add_run(str(value))
            set_run_font(run, east=BODY_EAST, latin=BODY_LATIN, size=font_size)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    # Keep a multi-row table together where it fits on one page.  A table that
    # is longer than a page will still break naturally; repeat-header remains
    # enabled for that case.
    for row in table.rows[:-1]:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.keep_with_next = True
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(0)
    spacer.paragraph_format.line_spacing = 0.5


def add_figure(doc: Document, spec: dict[str, Any], number: str) -> None:
    path = Path(spec["path"])
    if not path.is_file():
        raise FileNotFoundError(f"figure missing: {path}")
    picture_paragraph = doc.add_paragraph()
    fmt = picture_paragraph.paragraph_format
    fmt.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fmt.first_line_indent = None
    fmt.space_before = Pt(6)
    fmt.space_after = Pt(3)
    fmt.line_spacing = 1.0
    fmt.keep_with_next = True
    picture_paragraph.add_run().add_picture(str(path), width=Cm(spec["width"]))
    caption = doc.add_paragraph()
    cfit = caption.paragraph_format
    cfit.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cfit.first_line_indent = None
    cfit.space_before = Pt(0)
    cfit.space_after = Pt(7)
    cfit.line_spacing = 1.0
    run = caption.add_run(f"图{number}  {spec['caption']}")
    set_run_font(run, east=BODY_EAST, latin=BODY_LATIN, size=10.5)


def add_equation(doc: Document, formula: str, number: str) -> None:
    paragraph = doc.add_paragraph()
    fmt = paragraph.paragraph_format
    fmt.first_line_indent = None
    fmt.alignment = WD_ALIGN_PARAGRAPH.LEFT
    fmt.line_spacing = 1.5
    fmt.space_before = Pt(3)
    fmt.space_after = Pt(3)
    fmt.tab_stops.add_tab_stop(Cm(7.7), WD_TAB_ALIGNMENT.CENTER)
    fmt.tab_stops.add_tab_stop(Cm(15.7), WD_TAB_ALIGNMENT.RIGHT)
    run = paragraph.add_run(f"\t{formula}\t（{number}）")
    set_run_font(run, east="宋体", latin="Cambria Math", size=11.5)


def add_code_block(doc: Document, text: str) -> None:
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.columns[0].width = Cm(15.6)
    cell = table.cell(0, 0)
    cell.width = Cm(15.6)
    for edge in ("top", "left", "bottom", "right"):
        add_cell_border(cell, edge=edge, size=4)
    shade_cell(cell, "F4F7FA")
    cell.text = ""
    first = True
    for line in text.splitlines():
        paragraph = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        paragraph.paragraph_format.first_line_indent = None
        paragraph.paragraph_format.line_spacing = 1.0
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(0)
        run = paragraph.add_run(line if line else " ")
        set_run_font(run, east="宋体", latin=CODE_FONT, size=8.5)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(0)
    spacer.paragraph_format.line_spacing = 0.5


def _replace_references(blocks: list[dict[str, Any]], sequence: list[str]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for block in blocks:
        if block["kind"] == "references_heading":
            result.append({"kind": "h1", "text": "参考文献"})
        elif block["kind"] == "references":
            for index, key in enumerate(sequence, start=1):
                result.append({"kind": "reference", "number": index, "text": assets.REFERENCES[key]})
        else:
            result.append(block)
    return result


def add_reference(doc: Document, number: int, text: str) -> None:
    paragraph = doc.add_paragraph()
    fmt = paragraph.paragraph_format
    fmt.first_line_indent = None
    fmt.left_indent = Cm(0.74)
    fmt.first_line_indent = Cm(-0.74)
    fmt.line_spacing = 1.25
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(2)
    fmt.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = paragraph.add_run(f"[{number}] {text}")
    set_run_font(run, east=BODY_EAST, latin=BODY_LATIN, size=10.5)


def add_abstract_front(doc: Document, pages: dict[str, str], citation_order: dict[str, int],
                       ref_numbers: dict[str, str]) -> None:
    add_front_heading(doc, "摘    要")
    zh_text = (HERE / "thesis_abstract_zh.txt").read_text(encoding="utf-8").strip()
    body_paragraph(
        doc, zh_text, citation_order=citation_order, ref_numbers=ref_numbers,
    )
    blank = doc.add_paragraph()
    blank.paragraph_format.space_before = Pt(0)
    blank.paragraph_format.space_after = Pt(0)
    keywords = doc.add_paragraph()
    keywords.paragraph_format.first_line_indent = None
    keywords.paragraph_format.space_before = Pt(0)
    keywords.paragraph_format.space_after = Pt(0)
    keywords.paragraph_format.line_spacing = 1.25
    keyword_run = keywords.add_run("关键词：")
    set_run_font(keyword_run, east=HEAD_EAST, latin=BODY_LATIN, size=12, bold=True)
    keywords_run = keywords.add_run("开源软件演化；Python 抽象语法树；Git 历史；依赖分析；风险传播")
    set_run_font(keywords_run, east=HEAD_EAST, latin=BODY_LATIN, size=12, bold=True)

    # English title and Abstract start on a new page.
    english_title = doc.add_paragraph()
    english_title.paragraph_format.page_break_before = True
    english_title.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    english_title.paragraph_format.first_line_indent = None
    english_title.paragraph_format.line_spacing = 1.25
    english_title.paragraph_format.space_before = Pt(0)
    english_title.paragraph_format.space_after = Pt(0)
    title_run = english_title.add_run(assets.TITLE_EN)
    set_run_font(title_run, east="Times New Roman", latin="Times New Roman", size=15, bold=True)

    add_front_heading(doc, "Abstract", english=True)
    en_text = (HERE / "thesis_abstract_en.txt").read_text(encoding="utf-8").strip()
    body_paragraph(
        doc, en_text, east="Times New Roman", latin="Times New Roman",
        citation_order=citation_order, ref_numbers=ref_numbers,
    )
    blank = doc.add_paragraph()
    blank.paragraph_format.space_before = Pt(0)
    blank.paragraph_format.space_after = Pt(0)
    key_words = doc.add_paragraph()
    key_words.paragraph_format.first_line_indent = None
    key_words.paragraph_format.line_spacing = 1.25
    key_words.paragraph_format.space_before = Pt(0)
    key_words.paragraph_format.space_after = Pt(0)
    label_run = key_words.add_run("Key Words: ")
    set_run_font(label_run, east="Times New Roman", latin="Times New Roman", size=12, bold=True)
    words_run = key_words.add_run(
        "Open-source software evolution; Python abstract syntax tree; Git history; Dependency analysis; Risk propagation"
    )
    set_run_font(words_run, east="Times New Roman", latin="Times New Roman", size=12, bold=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", help="JSON mapping TOC entry text to printed page number")
    parser.add_argument("--output", default=str(HERE / "DepTrace_毕业论文.docx"))
    args = parser.parse_args()
    pages = json.loads(Path(args.pages).read_text(encoding="utf-8")) if args.pages else {}
    blocks = load_blocks()
    citation_order, citation_sequence = collect_citation_order(blocks)
    blocks = _replace_references(blocks, citation_sequence)
    figure_numbers, table_numbers, equation_numbers = assigned_assets(blocks)
    ref_numbers: dict[str, str] = {}
    ref_numbers.update({key: f"图{value}"[1:] for key, value in figure_numbers.items()})
    ref_numbers.update({key: f"表{value}"[1:] for key, value in table_numbers.items()})
    ref_numbers.update(equation_numbers)
    entries = toc_entries_from_blocks(blocks)
    (HERE / "toc_entries.json").write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    document = Document()
    set_style_fonts(document)
    cover_section = document.sections[0]
    configure_page(cover_section, header_footer=False)
    add_cover(document)

    front_section = document.add_section(WD_SECTION.NEW_PAGE)
    configure_page(front_section, header_footer=True)
    set_page_number_format(front_section, fmt="upperRoman", start=1)
    configure_header(front_section, assets.TITLE_ZH)
    configure_footer(front_section)
    add_abstract_front(document, pages, citation_order, ref_numbers)
    add_toc(document, entries, pages)

    main_section = document.add_section(WD_SECTION.NEW_PAGE)
    configure_page(main_section, header_footer=True)
    set_page_number_format(main_section, fmt="decimal", start=1)
    configure_header(main_section, assets.TITLE_ZH)
    configure_footer(main_section)

    first_main_heading = True
    for block in blocks:
        kind = block["kind"]
        if kind == "h1":
            add_heading(document, block["text"], 1, page_break=not first_main_heading,
                        centered=True if (block["text"] in {"引言", "结论", "参考文献", "致谢"}
                                          or block["text"].startswith("附录")) else False)
            first_main_heading = False
        elif kind == "h2":
            add_heading(document, block["text"], 2)
        elif kind == "h3":
            add_heading(document, block["text"], 3)
        elif kind == "para":
            body_paragraph(document, block["text"], citation_order=citation_order, ref_numbers=ref_numbers)
        elif kind == "figure":
            add_figure(document, assets.FIGURES_REG[block["key"]], figure_numbers[block["key"]])
        elif kind == "table":
            add_table(document, assets.TABLES[block["key"]], table_numbers[block["key"]])
        elif kind == "equation":
            add_equation(document, assets.EQUATIONS[block["key"]], equation_numbers[block["key"]])
        elif kind == "code":
            add_code_block(document, block["text"])
        elif kind == "reference":
            add_reference(document, block["number"], block["text"])
        else:
            raise ValueError(f"unsupported block kind: {kind}")

    document.core_properties.title = assets.TITLE_ZH
    document.core_properties.subject = "大连理工大学本科毕业设计（论文）"
    document.core_properties.author = "陈子杨"
    document.core_properties.keywords = "开源软件演化；Python AST；Git；依赖分析；风险传播"
    document.core_properties.comments = "DepTrace course project, individual work."
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    document.save(output)
    print(f"Wrote {output}")
    print(f"TOC entries: {len(entries)}; figures: {len(figure_numbers)}; tables: {len(table_numbers)}; equations: {len(equation_numbers)}")
    print("Citations:", ", ".join(f"{key}={citation_order[key]}" for key in citation_sequence))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
